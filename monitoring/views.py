import csv
import urllib.parse
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Max, Min, Sum
from django.shortcuts import get_object_or_404, render
from django.http import StreamingHttpResponse
from django.utils import timezone
from django.utils.translation import gettext as _

from iot.models import Device, Sensor, SensorType
from users.decorators import allowed_users
from users.models import Role

from .models import EnergySummary, PeriodType, Reading
from .services import date_range_from_request

# Everyone who signs in may read monitoring data for now. Phase 5 can narrow this list.
MONITOR_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN, Role.OPERATOR]
PAGE_SIZE = 50


class Echo:
    """File-like object for csv.writer that returns what it is given (for streaming)."""

    def write(self, value):
        return value


def filter_readings(request, start, end):
    readings = Reading.objects.select_related(
        "sensor__device__machine__building__location"
    ).filter(measured_at__gte=start, measured_at__lt=end)
    device_id = request.GET.get("device", "")
    if device_id.isdigit():
        readings = readings.filter(sensor__device_id=device_id)
    sensor_type = request.GET.get("sensor_type", "")
    if sensor_type in SensorType.values:
        readings = readings.filter(sensor__sensor_type=sensor_type)
    return readings


def query_without_page(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def monitoring_list(request):
    date_from, date_to, start, end = date_range_from_request(request)
    readings = filter_readings(request, start, end).order_by("-measured_at")
    page_obj = Paginator(readings, PAGE_SIZE).get_page(request.GET.get("page"))

    context = {
        "group": request.user.role,
        "page": "list",
        "page_obj": page_obj,
        "total": readings.count(),
        "devices": Device.objects.order_by("serial_number"),
        "sensor_types": SensorType.choices,
        "filters": {
            "device": request.GET.get("device", ""),
            "sensor_type": request.GET.get("sensor_type", ""),
            "from": date_from.isoformat(),
            "to": date_to.isoformat(),
        },
        "query": query_without_page(request),
        "title": _("Monitoring"),
        "legend": _("Monitoring"),
    }
    return render(request, "monitoring/monitoring.html", context)


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def monitoring_sensor(request, pk):
    sensor = get_object_or_404(
        Sensor.objects.select_related("device__machine__building__location"), pk=pk
    )
    date_from, date_to, start, end = date_range_from_request(request)
    readings = Reading.objects.filter(sensor=sensor, measured_at__gte=start, measured_at__lt=end)
    stats = readings.aggregate(
        total=Count("id"), minimum=Min("value"), maximum=Max("value"), average=Avg("value")
    )
    page_obj = Paginator(readings.order_by("-measured_at"), PAGE_SIZE).get_page(request.GET.get("page"))

    context = {
        "group": request.user.role,
        "page": "detail",
        "sensor": sensor,
        "device": sensor.device,
        "stats": stats,
        "page_obj": page_obj,
        "filters": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "query": urllib.parse.urlencode({"from": date_from.isoformat(), "to": date_to.isoformat()}),
        "title": f"{sensor.get_sensor_type_display()} · {sensor.device.serial_number}",
        "legend": _("Monitoring"),
        # Live points are added only when the chart ends today; a past period must not change.
        "live_allowed": date_to >= timezone.localdate(),
    }
    return render(request, "monitoring/monitoring.html", context)


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def monitoring_export(request):
    date_from, date_to, start, end = date_range_from_request(request)
    readings = filter_readings(request, start, end).order_by("measured_at")
    writer = csv.writer(Echo())
    headers = [
        _("Measured at (local)"), _("Device"), _("Machine"), _("Location"),
        _("Sensor type"), _("Unit"), _("Value"), _("Quality"),
    ]

    def rows():
        # BOM first, so Excel opens the UTF-8 file with the right characters.
        yield "\ufeff" + writer.writerow(headers)
        for reading in readings.iterator(chunk_size=1000):
            sensor = reading.sensor
            yield writer.writerow([
                timezone.localtime(reading.measured_at).strftime("%Y-%m-%d %H:%M:%S"),
                sensor.device.serial_number,
                sensor.device.machine.name if sensor.device.machine else "",
                sensor.device.machine.location.name if sensor.device.machine else "",
                sensor.get_sensor_type_display(),
                sensor.unit,
                reading.value,
                reading.get_quality_display(),
            ])

    response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="monitoring-{date_from.isoformat()}-{date_to.isoformat()}.csv"'
    )
    return response


def energy_totals(start, end):
    """Energy per machine for hours in [start, end), largest first."""
    return (
        EnergySummary.objects.filter(period_type=PeriodType.HOUR, period_start__gte=start, period_start__lt=end)
        .values("machine_id", "machine__name", "machine__building__name", "machine__building__location__name")
        .annotate(kwh=Sum("energy_kwh"), cost=Sum("cost_usd"))
        .order_by("-kwh", "machine__name")
    )


@login_required
@allowed_users(allowed_roles=MONITOR_ROLES)
def energy_overview(request):
    date_from, date_to, start, end = date_range_from_request(request)
    rows = list(energy_totals(start, end))
    total_kwh = sum((row["kwh"] for row in rows), Decimal(0))
    total_cost = sum((row["cost"] or Decimal(0) for row in rows), Decimal(0))
    context = {
        "group": request.user.role,
        "page": "energy",
        "rows": rows,
        "total_kwh": total_kwh,
        "total_cost": total_cost,
        "has_cost": any(row["cost"] is not None for row in rows),
        "filters": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "query": urllib.parse.urlencode({"from": date_from.isoformat(), "to": date_to.isoformat()}),
        "title": _("Energy consumption"),
        "legend": _("Monitoring"),
    }
    return render(request, "monitoring/energy.html", context)
