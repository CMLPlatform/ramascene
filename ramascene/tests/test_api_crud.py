from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from ramascene.models import Job


class CatalogCrudApiTests(TestCase):
    def setUp(self):
        staff = User.objects.create_user(username="staff", password="test", is_staff=True)
        self.staff_client = APIClient()
        self.staff_client.force_authenticate(user=staff)
        self.public_client = APIClient()

    def test_catalog_resources_are_publicly_readable_and_staff_writable(self):
        resources = (
            ("products", {
                "name": "Electricity", "code": "p1", "global_id": 10, "parent_id": 0, "local_id": 1,
                "level": 2, "identifier": "LEAF", "leaf_children_global": "#", "leaf_children_local": "#",
            }),
            ("countries", {
                "name": "Netherlands", "code": "NL", "global_id": 20, "parent_id": 0, "local_id": 1,
                "level": 2, "identifier": "LEAF", "leaf_children_global": "#", "leaf_children_local": "#",
            }),
            ("indicators", {
                "name": "GHG", "unit": "kg", "global_id": 30, "parent_id": 0, "local_id": 1, "level": 1,
            }),
            ("modelling-products", {
                "name": "Electricity", "code": "p1", "global_id": 40, "parent_id": 0, "local_id": 1,
                "level": 2, "identifier": "LEAF", "leaf_children_global": "#", "leaf_children_local": "#",
            }),
        )

        for resource, body in resources:
            with self.subTest(resource=resource):
                collection_url = f"/api/catalog/{resource}/"
                create_response = self.public_client.post(collection_url, body, format="json")
                self.assertEqual(create_response.status_code, 403)
                self.assertEqual(self.public_client.get(collection_url).status_code, 200)

                create_response = self.staff_client.post(collection_url, body, format="json")
                self.assertEqual(create_response.status_code, 201)
                detail_url = f"{collection_url}{create_response.json()['id']}/"
                self.assertEqual(self.public_client.get(detail_url).status_code, 200)
                self.assertEqual(self.staff_client.patch(detail_url, {"name": "Updated"}, format="json").status_code, 200)
                self.assertEqual(self.staff_client.delete(detail_url).status_code, 204)


class JobCrudApiTests(TestCase):
    def setUp(self):
        staff = User.objects.create_user(username="staff", password="test", is_staff=True)
        self.staff_client = APIClient()
        self.staff_client.force_authenticate(user=staff)
        self.public_client = APIClient()

    def test_job_listing_is_staff_only(self):
        Job.objects.create(name="test job", status="completed")
        self.assertEqual(self.public_client.get("/api/jobs/").status_code, 403)
        response = self.staff_client.get("/api/jobs/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_active_job_cannot_be_deleted_but_terminal_job_can(self):
        active = Job.objects.create(name="active", status="started")
        response = self.staff_client.delete(f"/api/jobs/{active.id}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Job.objects.filter(pk=active.id).exists())

        completed = Job.objects.create(name="completed", status="completed")
        response = self.staff_client.delete(f"/api/jobs/{completed.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Job.objects.filter(pk=completed.id).exists())

    def test_public_job_polling_contract_is_unchanged(self):
        job = Job.objects.create(name="completed", status="completed", result={"value": 1})
        response = self.public_client.get(f"/api/jobs/{job.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"], {"value": 1})
