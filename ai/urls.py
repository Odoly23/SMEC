from django.urls import path

from . import api, views

app_name = "ai"

urlpatterns = [
    path("", views.anomaly_list, name="anomalies"),
    path("anomalies/<int:pk>/status/", views.anomaly_set_status, name="anomaly_status"),
    path("forecast/", views.forecast_page, name="forecast"),
    path("api/forecast/", api.ForecastSeriesAPI.as_view(), name="api_forecast"),
]
