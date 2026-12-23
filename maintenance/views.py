from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from monitoring.views import MONITOR_ROLES
from users.decorators import allowed_users
from users.models import Role

from .forms import WorkOrderForm
from .models import OrderStatus, WorkOrder
from .services import announce_done, announce_new_order, announce_reassignment

# Who may open the work order pages at all. Operators can read the list, not change anything.
VIEW_ROLES = MONITOR_ROLES
# Who may create and move orders. Technicians move only the orders given to them.
WORK_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN]
MANAGE_ROLES = [Role.ADMINISTRATOR, Role.MANAGER]
PAGE_SIZE = 25


def can_move(user, order):
    if user.role in MANAGE_ROLES:
        return True
    return user.role == Role.TECHNICIAN and order.assigned_to_id == user.pk


@login_required
@allowed_users(allowed_roles=VIEW_ROLES)
def work_order_list(request):
    status_filter = request.GET.get("status", "")
    orders = WorkOrder.objects.select_related("machine__building__location", "assigned_to")
    if status_filter in OrderStatus.values:
        orders = orders.filter(status=status_filter)
    page_obj = Paginator(orders, PAGE_SIZE).get_page(request.GET.get("page"))
    context = {
        "group": request.user.role,
        "page": "list",
        "page_obj": page_obj,
        "status_filter": status_filter,
        "statuses": OrderStatus.choices,
        "can_create": request.user.role in WORK_ROLES,
        "title": _("Maintenance"),
        "legend": _("Maintenance"),
    }
    return render(request, "maintenance/work_orders.html", context)


@login_required
@allowed_users(allowed_roles=WORK_ROLES)
def work_order_create(request):
    form = WorkOrderForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        order = form.save(commit=False)
        order.created_by = request.user
        order.save()
        announce_new_order(order)
        messages.success(request, _("The work order was created."))
        return redirect(order)
    context = {
        "group": request.user.role,
        "page": "form",
        "form": form,
        "order": None,
        "title": _("New work order"),
        "legend": _("Maintenance"),
    }
    return render(request, "maintenance/work_orders.html", context)


@login_required
@allowed_users(allowed_roles=MANAGE_ROLES)
def work_order_edit(request, pk):
    order = get_object_or_404(WorkOrder, pk=pk)
    previous_assignee_id = order.assigned_to_id
    form = WorkOrderForm(request.POST or None, instance=order)
    if request.method == "POST" and form.is_valid():
        form.save()
        announce_reassignment(order, previous_assignee_id)
        messages.success(request, _("The work order was saved."))
        return redirect(order)
    context = {
        "group": request.user.role,
        "page": "form",
        "form": form,
        "order": order,
        "title": _("Edit work order"),
        "legend": _("Maintenance"),
    }
    return render(request, "maintenance/work_orders.html", context)


@login_required
@allowed_users(allowed_roles=VIEW_ROLES)
def work_order_detail(request, pk):
    order = get_object_or_404(WorkOrder.objects.select_related("machine__building__location", "assigned_to", "created_by"), pk=pk)
    context = {
        "group": request.user.role,
        "page": "detail",
        "order": order,
        "can_move": can_move(request.user, order),
        "can_edit": request.user.role in MANAGE_ROLES,
        "next_statuses": [(value, label) for value, label in OrderStatus.choices if order.can_move_to(value)],
        "title": order.title,
        "legend": _("Maintenance"),
    }
    return render(request, "maintenance/work_orders.html", context)


@login_required
@allowed_users(allowed_roles=WORK_ROLES)
@require_POST
def work_order_move(request, pk):
    order = get_object_or_404(WorkOrder, pk=pk)
    if not can_move(request.user, order):
        raise PermissionDenied
    new_status = request.POST.get("status", "")
    if not order.can_move_to(new_status):
        messages.error(request, _("This order cannot change to that status."))
        return redirect(order)
    order.status = new_status
    order.completed_at = timezone.now() if new_status == OrderStatus.DONE else None
    order.save(update_fields=["status", "completed_at", "updated_at"])
    if new_status == OrderStatus.DONE:
        announce_done(order)
    messages.success(request, _("The status was updated."))
    return redirect(order)
