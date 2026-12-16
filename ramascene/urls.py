from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from ramascene import api

catalog_router = SimpleRouter()
catalog_router.register("products", api.ProductViewSet)
catalog_router.register("countries", api.CountryViewSet)
catalog_router.register("indicators", api.IndicatorViewSet)
catalog_router.register("modelling-products", api.ModellingProductViewSet)

urlpatterns = [
    path('api/catalog/', api.CatalogView.as_view(), name='catalog'),
    path('api/catalog/', include(catalog_router.urls)),
    path('api/jobs/', api.JobListView.as_view(), name='job-list'),
    path('api/jobs/<int:job_id>/', api.JobDetailView.as_view(), name='job-detail'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='api-docs'),
]
