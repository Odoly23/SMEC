from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from monitoring.views import MONITOR_ROLES
from users.decorators import allowed_users
from users.models import Role

from .forms import ControlRequestForm
from .models import ControlCommand, RequestStatus
from .services import announce_request, approve, reject

REQUEST_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN]
DECIDE_ROLES = [Role.ADMINISTRATOR, Role.MANAGER]
LIST_LIMIT = 100


def _render_list(request, form):
    commands = ControlCommand.objects.select_related("device", "machine", "requested_by", "decided_by")[:LIST_LIMIT]
    context = {
        "group": request.user.role,
        "page": "list",
        "commands": commands,
        "form": form,
        "can_request": request.user.role in REQUEST_ROLES,
        "can_decide": request.user.role in DECIDE_ROLES,
        "user_id": request.user.pk,
        "title": _("Simulated control"),
        "legend": _("Simulated control"),
    }
    return render(request, "control/control.html", context)


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def control_list(request):
    return _render_list(request, ControlRequestForm())


@login_required
@allowed_users(allowed_roles=REQUEST_ROLES)
@require_POST
def control_request(request):
    form = ControlRequestForm(request.POST)
    if not form.is_valid():
        return _render_list(request, form)
    command = ControlCommand.objects.create(
        device=form.cleaned_data["device"],
        machine=form.cleaned_data["device"].machine,
        requested_by=request.user,
        command=form.cleaned_data["command"],
        reason=form.cleaned_data["reason"],
    )
    announce_request(command)
    messages.success(request, _("The request was sent for approval."))
    return redirect("control:list")


@login_required
@allowed_users(allowed_roles=DECIDE_ROLES)
@require_POST
def control_decide(request, pk):
    command = get_object_or_404(ControlCommand, pk=pk)
    if command.status != RequestStatus.REQUESTED:
        messages.error(request, _("This request was already decided."))
    elif command.requested_by_id == request.user.pk:
        messages.error(request, _("You cannot approve or reject your own request."))
    elif request.POST.get("decision") == "approve":
        approve(command.pk, request.user)
        messages.success(request, _("The command was carried out in simulation."))
    elif request.POST.get("decision") == "reject":
        reject(command.pk, request.user)
        messages.success(request, _("The request was rejected."))
    else:
        messages.error(request, _("Choose approve or reject."))
    return redirect("control:list")
