from django.urls import path

from . import views

app_name = "iot"

urlpatterns = [
    path("", views.DeviceListView.as_view(), name="list"),
    path("new/", views.DeviceCreateView.as_view(), name="create"),
    path("<int:pk>/", views.DeviceDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.DeviceUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.DeviceDeleteView.as_view(), name="delete"),
    path("<int:pk>/regenerate-key/", views.device_regenerate_key, name="regenerate_key"),
    path("<int:device_pk>/sensors/new/", views.SensorCreateView.as_view(), name="sensor_create"),
    path("sensors/<int:pk>/edit/", views.SensorUpdateView.as_view(), name="sensor_update"),
    path("sensors/<int:pk>/delete/", views.SensorDeleteView.as_view(), name="sensor_delete"),
]
