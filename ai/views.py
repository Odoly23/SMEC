from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from machines.models import Machine
from monitoring.views import MONITOR_ROLES
from users.decorators import allowed_users
from users.models import Role

from .models import Anomaly, AnomalyStatus

# Who may change an anomaly's status. Operators can see anomalies but not decide on them.
DECIDE_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN]
PAGE_SIZE = 50


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def anomaly_list(request):
    status_filter = request.GET.get("status", "")
    anomalies = Anomaly.objects.select_related("machine__building__location")
    if status_filter in AnomalyStatus.values:
        anomalies = anomalies.filter(status=status_filter)
    page_obj = Paginator(anomalies, PAGE_SIZE).get_page(request.GET.get("page"))
    context = {
        "group": request.user.role,
        "page": "list",
        "page_obj": page_obj,
        "status_filter": status_filter,
        "statuses": AnomalyStatus.choices,
        "can_decide": request.user.role in DECIDE_ROLES,
        "title": _("AI analysis"),
        "legend": _("AI analysis"),
    }
    return render(request, "ai/analysis.html", context)


@login_required
@allowed_users(allowed_roles=DECIDE_ROLES)
@require_POST
def anomaly_set_status(request, pk):
    anomaly = get_object_or_404(Anomaly, pk=pk)
    new_status = request.POST.get("status", "")
    if new_status in AnomalyStatus.values:
        anomaly.status = new_status
        anomaly.save(update_fields=["status"])
    return redirect(request.POST.get("next") or "ai:anomalies")


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def forecast_page(request):
    machines = Machine.objects.order_by("name")
    chosen = machines.filter(pk=request.GET.get("machine")).first() or machines.first()
    context = {
        "group": request.user.role,
        "page": "forecast",
        "machines": machines,
        "machine": chosen,
        "model_version": "seasonal-median-4w-v1",
        "title": _("AI analysis"),
        "legend": _("AI analysis"),
    }
    return render(request, "ai/analysis.html", context)
