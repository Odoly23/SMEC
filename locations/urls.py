from django.urls import path

from . import views

app_name = "locations"

urlpatterns = [
    path("", views.LocationListView.as_view(), name="list"),
    path("new/", views.LocationCreateView.as_view(), name="create"),
    path("<int:pk>/", views.LocationDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.LocationUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.LocationDeleteView.as_view(), name="delete"),
    path("<int:location_pk>/buildings/new/", views.BuildingCreateView.as_view(), name="building_create"),
    path("buildings/<int:pk>/edit/", views.BuildingUpdateView.as_view(), name="building_update"),
    path("buildings/<int:pk>/delete/", views.BuildingDeleteView.as_view(), name="building_delete"),
]
