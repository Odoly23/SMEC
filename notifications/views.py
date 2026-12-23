from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .models import Notification
from .services import render_notification


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(recipient=request.user)
    page_obj = Paginator(notifications, 20).get_page(request.GET.get("page"))
    rows = []
    for notification in page_obj:
        title, message = render_notification(notification)
        rows.append({"notification": notification, "title": title, "message": message})

    context = {
        "group": request.user.role,
        "page": "list",
        "rows": rows,
        "page_obj": page_obj,
        "unread": notifications.filter(read_at__isnull=True).count(),
        "title": _("Notifications"),
        "legend": _("Notifications"),
    }
    return render(request, "notifications/notifications.html", context)


@login_required
def notification_open(request, pk):
    """Mark as read and go to the linked page."""
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return redirect(notification.url or "notifications:list")


@login_required
@require_POST
def notification_read_all(request):
    Notification.objects.filter(recipient=request.user, read_at__isnull=True).update(read_at=timezone.now())
    return redirect("notifications:list")
