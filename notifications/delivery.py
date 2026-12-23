"""Send queued email and Telegram notifications. Run by `manage.py send_notifications` every minute.

Each attempt is recorded. A message that keeps failing is marked failed after NOTIFICATION_MAX_ATTEMPTS,
so one broken address or a Telegram outage does not stop the other messages in the queue.
"""

import json
import urllib.request

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Channel, Notification, NotificationPreference, NotificationStatus
from .services import render_notification

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"
TELEGRAM_TIMEOUT_SECONDS = 10
ERROR_MAX_LENGTH = 255


class DeliveryError(Exception):
    pass


def absolute_url(path):
    if not path:
        return settings.SITE_URL
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return settings.SITE_URL + path


def message_text(notification):
    """Return (title, body) in the language the notification was created for."""
    title, message = render_notification(notification)
    body = message
    if notification.url:
        body = f"{message}\n\n{absolute_url(notification.url)}"
    return title, body


def send_email(notification):
    title, body = message_text(notification)
    send_mail(title, body, settings.DEFAULT_FROM_EMAIL, [notification.recipient.email])


def send_telegram(notification):
    if not settings.TELEGRAM_BOT_TOKEN:
        raise DeliveryError("Telegram is not configured")
    preference = NotificationPreference.objects.filter(user=notification.recipient).first()
    if preference is None or not preference.telegram_enabled or not preference.telegram_chat_id:
        raise DeliveryError("Telegram is switched off for this user")
    title, body = message_text(notification)
    payload = json.dumps({
        "chat_id": preference.telegram_chat_id,
        "text": f"{title}\n\n{body}",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    request = urllib.request.Request(
        TELEGRAM_API.format(token=settings.TELEGRAM_BOT_TOKEN),
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=TELEGRAM_TIMEOUT_SECONDS) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not result.get("ok"):
        raise DeliveryError(str(result.get("description", "Telegram refused the message")))


def clean_error(exc):
    text = str(exc) or exc.__class__.__name__
    if settings.TELEGRAM_BOT_TOKEN:
        text = text.replace(settings.TELEGRAM_BOT_TOKEN, "***")
    return text[:ERROR_MAX_LENGTH]


def deliver(notification):
    """Try to send one notification and record the result. Never raises."""
    try:
        if notification.channel == Channel.EMAIL:
            if not notification.recipient.email:
                raise DeliveryError("The account has no email address")
            send_email(notification)
        elif notification.channel == Channel.TELEGRAM:
            send_telegram(notification)
        else:
            raise DeliveryError(f"Channel {notification.channel} is not sent from the queue")
    except Exception as exc:  # any failure is recorded; the queue keeps going
        notification.attempts += 1
        notification.last_error = clean_error(exc)
        if notification.attempts >= settings.NOTIFICATION_MAX_ATTEMPTS:
            notification.status = NotificationStatus.FAILED
        notification.save(update_fields=["attempts", "last_error", "status"])
        return False
    notification.status = NotificationStatus.SENT
    notification.sent_at = timezone.now()
    notification.attempts += 1
    notification.last_error = ""
    notification.save(update_fields=["status", "sent_at", "attempts", "last_error"])
    return True


def pending_queue(limit):
    return (
        Notification.objects.filter(
            status=NotificationStatus.PENDING,
            channel__in=[Channel.EMAIL, Channel.TELEGRAM],
        )
        .select_related("recipient")
        .order_by("id")[:limit]
    )
