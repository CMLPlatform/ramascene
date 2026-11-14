"""Baseline jobs that use the precomputed B @ L and total output give the same numbers as the full calculation.

Routes two (BL), three and four (x) skip the Leontief inverse when BL_<v>.npy / x_<v>.npy exist. Each test runs a job
with those files and again with them hidden, and compares the results. It also checks that the fast path is
really taken, and that a scenario never uses it. Needs a converted dataset that went through
scripts/upgrade_dataset.py (or convert_exiobase.py); skipped otherwise.
"""
import json
import os

import numpy as np
import pytest
from celery import current_app
from django.core.management import call_command
from rest_framework.test import APIClient

ROOT = os.environ.get("DATASETS_DIR", "")
VERSION = os.environ.get("DATASETS_VERSION", "v5")
META = os.path.join(ROOT, f"dataset_{VERSION}.json")


def _year():
    with open(META) as fh:
        return json.load(fh)["years"][-2]


def _has_fast_files():
    if not os.path.exists(META):
        return False
    folder = os.path.join(ROOT, str(_year()))
    return all(os.path.exists(os.path.join(folder, f"{n}_{VERSION}.npy")) for n in ("BL", "x"))


pytestmark = pytest.mark.skipif(not _has_fast_files(), reason="dataset without BL and x files")


@pytest.fixture()
def resource():
    call_command("populateHierarchies", verbosity=0)
    yield
    call_command("clear_models", verbosity=0)


@pytest.fixture()
def eager_celery():
    previous = current_app.conf.task_always_eager
    current_app.conf.task_always_eager = True
    yield
    current_app.conf.task_always_eager = previous


def run(selection):
    client = APIClient()
    response = client.post("/api/jobs/", {"action": "default", "querySelection": selection}, format="json")
    assert response.status_code == 202, response.content
    body = client.get(response.json()["status_url"]).json()
    assert body["status"] == "completed", body
    return body["result"]["rawResultData"]


def selection(viz, dim, sectors, countries, indicator):
    return {"dimType": dim, "vizType": viz, "nodesSec": sectors, "nodesReg": countries, "extn": [indicator],
            "year": [str(_year())]}


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("viz,dim,key", [("Geographic", "Contribution", "BL"), ("Geographic", "Hotspot", "x"),
                                          ("Sectoral", "Hotspot", "x")])
def test_fast_path_equals_full_calculation(resource, eager_celery, monkeypatch, viz, dim, key):
    from ramascene import querymanagement
    from ramascene.models import Country, Indicator, Product

    ghg = Indicator.objects.get(name="GHG emissions: Total").global_id
    # a single industry, so the selection is not just "everything"
    coal = Product.objects.get(name="Production of electricity by coal", identifier="LEAF").global_id
    countries = list(Country.objects.filter(identifier="LEAF").values_list("global_id", flat=True))
    sel = selection(viz, dim, [coal], countries, ghg)

    real = querymanagement.get_optional_numpy_object
    served = []

    def spy(year, name):
        out = real(year, name)
        served.append((name, out is not None))
        return out

    monkeypatch.setattr(querymanagement, "get_optional_numpy_object", spy)
    fast = run(sel)
    assert (key, True) in served, f"the {key} file was not used: {served}"

    monkeypatch.setattr(querymanagement, "get_optional_numpy_object", lambda year, name: None)
    full = run(sel)

    assert fast.keys() == full.keys()
    for name in fast:
        assert fast[name] == pytest.approx(full[name], rel=1e-9, abs=1e-6), name
    assert sum(abs(v) for v in fast.values()) > 0


@pytest.mark.django_db(transaction=True)
def test_a_scenario_does_not_use_the_precomputed_arrays(resource, eager_celery, monkeypatch):
    """With model_details the matrices change, so BL and x must not be read."""
    from ramascene import querymanagement
    from ramascene.models import Country, Indicator

    asked = []
    monkeypatch.setattr(querymanagement, "get_optional_numpy_object",
                        lambda year, name: asked.append(name) or pytest.fail("scenario read a precomputed array"))
    ghg = Indicator.objects.get(name="GHG emissions: Total").global_id
    nl = Country.objects.get(code="NL", identifier="LEAF").global_id
    from ramascene.models import ModellingProduct
    final = ModellingProduct.objects.get(name__startswith="Y:").global_id if ModellingProduct.objects.filter(
        name__startswith="Y:").exists() else None
    if final is None:
        pytest.skip("no final consumption node in the modelling tree")
    from ramascene.models import Product
    coal = Product.objects.get(name="Production of electricity by coal", identifier="LEAF").global_id
    client = APIClient()
    payload = {"action": "model", "querySelection": selection("Geographic", "Contribution", [coal], [nl], ghg),
               "model_details": [{"product": [coal], "originReg": [nl], "consumedBy": [final], "consumedReg": [nl],
                                  "techChange": ["-10"]}]}
    response = client.post("/api/jobs/", payload, format="json")
    assert response.status_code == 202, response.content
    assert client.get(response.json()["status_url"]).json()["status"] == "completed"
    assert asked == []
