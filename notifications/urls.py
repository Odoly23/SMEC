from django.urls import path

from . import api, views

app_name = "notifications"

urlpatterns = [
    path("", views.notification_list, name="list"),
    path("open/<int:pk>/", views.notification_open, name="open"),
    path("read-all/", views.notification_read_all, name="read_all"),
    path("settings/", views.notification_settings, name="settings"),
    path("api/badge/", api.APINotifBadge.as_view(), name="api_badge"),
    path("api/latest/", api.APINotifLatest.as_view(), name="api_latest"),
]
