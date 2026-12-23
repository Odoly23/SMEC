from django.urls import path

from . import api, views

app_name = "monitoring"

urlpatterns = [
    path("", views.monitoring_list, name="list"),
    path("sensor/<int:pk>/", views.monitoring_sensor, name="sensor"),
    path("export/", views.monitoring_export, name="export"),
    path("api/sensors/", api.DeviceSensorsAPI.as_view(), name="api_sensors"),
    path("api/readings/", api.DeviceReadingsAPI.as_view(), name="api_readings"),
    path("api/sensor/<int:pk>/series/", api.SensorSeriesAPI.as_view(), name="api_series"),
]
