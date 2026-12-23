from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .forms import NotificationPreferenceForm
from .models import Channel, Notification, NotificationPreference
from .services import render_notification

IN_APP = Channel.IN_APP


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(recipient=request.user, channel=IN_APP)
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
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user, channel=IN_APP)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return redirect(notification.url or "notifications:list")


@login_required
@require_POST
def notification_read_all(request):
    Notification.objects.filter(
        recipient=request.user, channel=IN_APP, read_at__isnull=True,
    ).update(read_at=timezone.now())
    return redirect("notifications:list")


@login_required
def notification_settings(request):
    """Choose where to receive notifications besides the app: email and/or Telegram."""
    preference, _created = NotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = NotificationPreferenceForm(request.POST, instance=preference, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, _("Your notification settings were saved."))
            return redirect("notifications:settings")
    else:
        form = NotificationPreferenceForm(instance=preference, user=request.user)
    context = {
        "group": request.user.role,
        "page": "settings",
        "form": form,
        "has_email": bool(request.user.email),
        "telegram_ready": bool(settings.TELEGRAM_BOT_TOKEN),
        "title": _("Notification settings"),
        "legend": _("Notifications"),
    }
    return render(request, "notifications/notifications.html", context)

