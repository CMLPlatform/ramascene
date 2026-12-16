from django.conf import settings
from django.shortcuts import get_object_or_404
from django.urls import reverse
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from ramascene import dataset, services
from ramascene.models import Country, Indicator, Job, ModellingProduct, Product
from ramascene.nuts2 import load_nuts2
from ramascene.serializers import (
    CountrySerializer,
    IndicatorSerializer,
    JobRequestSerializer,
    JobSerializer,
    ModellingProductSerializer,
    ProductSerializer,
)

# default cap on jobs that are queued or running at the same time (one class of 20-50 students)
DEFAULT_MAX_ACTIVE_JOBS = 50


class StaffWritablePermission(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or bool(request.user and request.user.is_staff)


class JobListView(APIView):
    """Create a calculation job or list jobs for staff."""

    authentication_classes = [BasicAuthentication, SessionAuthentication]

    def get_permissions(self):
        if self.request.method == "POST":
            return [AllowAny()]
        return [IsAdminUser()]

    @extend_schema(responses=JobSerializer(many=True))
    def get(self, request):
        return Response(JobSerializer(Job.objects.all(), many=True).data)

    @extend_schema(
        request=JobRequestSerializer,
        responses={
            202: inline_serializer("JobAccepted", {
                "job_id": serializers.IntegerField(),
                "status": serializers.CharField(),
                "status_url": serializers.CharField(),
            }),
            400: OpenApiResponse(description="The request body is not valid."),
            429: OpenApiResponse(description="The server is busy. Try again in a few minutes."),
        },
    )
    def post(self, request):
        serializer = JobRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        limit = getattr(settings, "RAMASCENE_MAX_ACTIVE_JOBS", DEFAULT_MAX_ACTIVE_JOBS)
        if Job.objects.filter(status="started").count() >= limit:
            return Response({"detail": "The server is busy. Try again in a few minutes."},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)

        job = services.submit_job(serializer.validated_data)
        return Response({
            "job_id": job.id,
            "status": job.status,
            "status_url": reverse("job-detail", args=[job.id]),
        }, status=status.HTTP_202_ACCEPTED)


class JobDetailView(APIView):
    """Read a job, or delete a completed/failed job as staff."""

    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [StaffWritablePermission]

    @extend_schema(
        responses={
            200: JobSerializer,
            404: OpenApiResponse(description="No job with this id."),
        },
    )
    def get(self, request, job_id):
        job = get_object_or_404(Job, pk=job_id)
        body = JobSerializer(job).data
        if job.status != "completed":
            body.pop("result")
        return Response(body)

    @extend_schema(
        responses={
            204: OpenApiResponse(description="The terminal job was deleted."),
            403: OpenApiResponse(description="Staff authentication is required."),
            404: OpenApiResponse(description="No job with this id."),
            409: OpenApiResponse(description="An active job cannot be deleted."),
        },
    )
    def delete(self, request, job_id):
        job = get_object_or_404(Job, pk=job_id)
        if job.status not in {"completed", "failed"}:
            return Response({"detail": "An active job cannot be deleted."},
                            status=status.HTTP_409_CONFLICT)
        job.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductViewSet(ModelViewSet):
    queryset = Product.objects.all().order_by("id")
    serializer_class = ProductSerializer
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [StaffWritablePermission]


class CountryViewSet(ModelViewSet):
    queryset = Country.objects.all().order_by("id")
    serializer_class = CountrySerializer
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [StaffWritablePermission]


class IndicatorViewSet(ModelViewSet):
    queryset = Indicator.objects.all().order_by("id")
    serializer_class = IndicatorSerializer
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [StaffWritablePermission]


class ModellingProductViewSet(ModelViewSet):
    queryset = ModellingProduct.objects.all().order_by("id")
    serializer_class = ModellingProductSerializer
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [StaffWritablePermission]


class CatalogView(APIView):
    """Selectable products, countries, indicators and years, with the global ids the calculations use."""

    authentication_classes = []
    permission_classes = []

    @extend_schema(responses=inline_serializer("Catalog", {
        "years": serializers.ListField(child=serializers.IntegerField()),
        "nowcast_years": serializers.ListField(child=serializers.IntegerField()),
        "unavailable": serializers.DictField(),
        "source": serializers.CharField(),
        "products": serializers.ListField(child=serializers.DictField()),
        "sector_nodes": serializers.ListField(child=serializers.DictField()),
        "countries": serializers.ListField(child=serializers.DictField()),
        "indicators": serializers.ListField(child=serializers.DictField()),
        "nuts2": serializers.JSONField(),
        "consumers": serializers.ListField(child=serializers.DictField()),
    }))
    def get(self, request):
        products = Product.objects.filter(identifier="LEAF").order_by("name")
        sector_nodes = Product.objects.exclude(identifier="LEAF").order_by("global_id")
        countries = Country.objects.filter(identifier="LEAF").order_by("name")
        indicators = Indicator.objects.order_by("global_id")
        consumers = ModellingProduct.objects.filter(identifier__in=["LEAF", "FINALCONSUMPTION"]).order_by("name")
        by_name = {i.name: i.global_id for i in indicators}
        unavailable = {str(y): sorted(by_name[n] for n in dataset.unavailable(y) if n in by_name)
                       for y in dataset.years() if dataset.unavailable(y)}
        return Response({
            "years": dataset.years(),
            "nowcast_years": dataset.nowcast_years(),
            "unavailable": unavailable,
            "source": dataset.source(),
            "products": [{"global_id": p.global_id, "name": p.name, "code": p.code, "parent_id": p.parent_id}
                         for p in products],
            # the total, themes and groups: a job can select any of them, the server expands it to its industries
            "sector_nodes": [{"global_id": n.global_id, "name": n.name, "code": n.code, "level": n.level,
                              "parent_id": n.parent_id} for n in sector_nodes],
            "countries": [{"global_id": c.global_id, "name": c.name, "code": c.code} for c in countries],
            "indicators": [{"global_id": i.global_id, "name": i.name, "unit": i.unit, "parent_id": i.parent_id,
                            "level": i.level} for i in indicators],
            "nuts2": load_nuts2(),
            "consumers": [{"global_id": m.global_id, "name": m.name, "final": m.identifier == "FINALCONSUMPTION"}
                          for m in consumers],
        })
