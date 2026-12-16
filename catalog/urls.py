"""URL routes for browsing and administering the lab catalog."""

from django.urls import path

from catalog.manage_views import (
    CatalogManageView,
    PackageCreateView,
    PackageDeleteView,
    PackageUpdateView,
    TestCreateView,
    TestDeleteView,
    TestUpdateView,
)
from catalog.views import (
    CatalogListView,
    PackageDetailView,
    TestDetailView,
)

app_name = "catalog"

urlpatterns = [
    path("", CatalogListView.as_view(), name="list"),
    path("manage/", CatalogManageView.as_view(), name="manage"),
    path("tests/new/", TestCreateView.as_view(), name="test_create"),
    path("tests/<int:pk>/", TestDetailView.as_view(), name="test_detail"),
    path("tests/<int:pk>/edit/", TestUpdateView.as_view(), name="test_update"),
    path("tests/<int:pk>/delete/", TestDeleteView.as_view(), name="test_delete"),
    path("packages/new/", PackageCreateView.as_view(), name="package_create"),
    path("packages/<int:pk>/", PackageDetailView.as_view(), name="package_detail"),
    path("packages/<int:pk>/edit/", PackageUpdateView.as_view(), name="package_update"),
    path("packages/<int:pk>/delete/", PackageDeleteView.as_view(), name="package_delete"),
]
