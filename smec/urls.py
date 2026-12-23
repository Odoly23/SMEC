from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.i18n import JavaScriptCatalog

urlpatterns = [
    path("admin/", admin.site.urls),
    path("users/", include(("users.urls", "users"), namespace="users")),
    path("locations/", include(("locations.urls", "locations"), namespace="locations")),
    path("machines/", include(("machines.urls", "machines"), namespace="machines")),
    path("iot/", include(("iot.urls", "iot"), namespace="iot")),
    path("monitoring/", include(("monitoring.urls", "monitoring"), namespace="monitoring")),
    path("ai/", include(("ai.urls", "ai"), namespace="ai")),
    path("maintenance/", include(("maintenance.urls", "maintenance"), namespace="maintenance")),
    path("control/", include(("control.urls", "control"), namespace="control")),
    path("reports/", include(("reports.urls", "reports"), namespace="reports")),
    path("notifications/", include(("notifications.urls", "notifications"), namespace="notifications")),
    path("jsi18n/", JavaScriptCatalog.as_view(packages=["main"]), name="javascript-catalog"),
    path("", include(("main.urls", "main"), namespace="main")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = "main.views.permission_denied"
handler404 = "main.views.page_not_found"
handler500 = "main.views.server_error"
