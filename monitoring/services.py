import datetime

from django.utils import timezone

from iot.models import DeviceStatus


def date_range_from_request(request, default_days=7, max_days=366):
    """Read ?from=YYYY-MM-DD&to=YYYY-MM-DD in local time and return UTC-aware bounds.

    The end bound is exclusive: the whole "to" day is included.
    """
    today = timezone.localdate()
    try:
        date_from = datetime.date.fromisoformat(request.GET.get("from", ""))
    except ValueError:
        date_from = today - datetime.timedelta(days=default_days)
    try:
        date_to = datetime.date.fromisoformat(request.GET.get("to", ""))
    except ValueError:
        date_to = today
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    if (date_to - date_from).days > max_days:
        date_from = date_to - datetime.timedelta(days=max_days)

    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.datetime.combine(date_from, datetime.time.min), tz)
    end = timezone.make_aware(
        datetime.datetime.combine(date_to + datetime.timedelta(days=1), datetime.time.min), tz
    )
    return date_from, date_to, start, end


def mark_device_seen(device):
    """Called after a device sends readings: it is online now unless disabled."""
    device.last_seen_at = timezone.now()
    if device.status != DeviceStatus.DISABLED:
        device.status = DeviceStatus.ONLINE
    device.save(update_fields=["last_seen_at", "status", "updated_at"])
