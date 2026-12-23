"""What each report contains. Each builder returns the same structure, so PDF and Excel match.

All text is translated under translation.override(language), which the service applies before a builder runs.
Numbers are kept as numbers (Excel can sum them); the PDF formats them.
"""

import datetime
from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone, formats
from django.utils.translation import gettext as _

from ai.models import Anomaly
from maintenance.models import OrderStatus, WorkOrder
from monitoring.models import EnergySummary, PeriodType
from locations.models import Location
from users.models import Role

from .models import ReportType

MONITOR_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN, Role.OPERATOR]
WORK_ROLES = [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN]


@dataclass
class Report:
    title: str
    subtitle: str
    sheet: str
    headers: list
    rows: list = field(default_factory=list)
    summary: list = field(default_factory=list)  # (label, value) pairs


def _local(value):
    """Local, timezone-free datetime (Excel cannot store timezone-aware values)."""
    if value is None:
        return None
    return timezone.localtime(value).replace(tzinfo=None)


def _period_text(params):
    return f"{params['date_from']} – {params['date_to']}"


def _utc_bounds(params):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.datetime.combine(params["date_from"], datetime.time.min), tz)
    end = timezone.make_aware(
        datetime.datetime.combine(params["date_to"] + datetime.timedelta(days=1), datetime.time.min), tz,
    )
    return start, end


def build_energy(params):
    start, end = _utc_bounds(params)
    qs = EnergySummary.objects.filter(period_type=PeriodType.HOUR, period_start__gte=start, period_start__lt=end)
    location_name = _("All locations")
    if params.get("location_id"):
        qs = qs.filter(machine__building__location_id=params["location_id"])
        location_name = Location.objects.get(pk=params["location_id"]).name
    rows = (
        qs.values("machine__name", "machine__building__name", "machine__building__location__name")
        .annotate(kwh=Sum("energy_kwh"), cost=Sum("cost_usd"))
        .order_by("-kwh", "machine__name")
    )
    table, total_kwh, total_cost = [], Decimal(0), Decimal(0)
    for row in rows:
        cost = row["cost"]
        table.append([
            row["machine__building__location__name"], row["machine__building__name"], row["machine__name"],
            float(row["kwh"]), None if cost is None else float(cost),
        ])
        total_kwh += row["kwh"]
        total_cost += cost or Decimal(0)
    return Report(
        title=_("Energy per machine"),
        subtitle=f"{_period_text(params)} · {location_name}",
        sheet=_("Energy"),
        headers=[_("Location"), _("Building"), _("Machine"), _("Energy (kWh)"), _("Cost (USD)")],
        rows=table,
        summary=[(_("Total kWh"), float(total_kwh)), (_("Total cost (USD)"), float(total_cost) if total_cost else None)],
    )


def build_anomalies(params):
    start, end = _utc_bounds(params)
    anomalies = Anomaly.objects.select_related("machine").filter(detected_at__gte=start, detected_at__lt=end)
    reason_labels = {
        "energy_above_normal": _("Higher than usual"),
        "energy_below_normal": _("Lower than usual"),
    }
    status_labels = dict(Anomaly._meta.get_field("status").choices)
    table = []
    for item in anomalies:
        table.append([
            _local(item.detected_at), item.machine.name if item.machine else "–",
            float(item.actual_kwh) if item.actual_kwh is not None else None,
            float(item.expected_kwh) if item.expected_kwh is not None else None,
            float(item.score), str(reason_labels.get(item.reason_key, item.reason_key)),
            str(status_labels.get(item.status, item.status)),
        ])
    return Report(
        title=_("Unusual energy use"),
        subtitle=_period_text(params),
        sheet=_("Unusual use"),
        headers=[_("Hour"), _("Machine"), _("Measured (kWh)"), _("Expected (kWh)"), _("Score"), _("Reason"), _("Status")],
        rows=table,
        summary=[(_("Unusual hours"), len(table))],
    )


def build_work_orders(params):
    start, end = _utc_bounds(params)
    orders = WorkOrder.objects.select_related("machine", "assigned_to").filter(created_at__gte=start, created_at__lt=end)
    if params.get("status"):
        orders = orders.filter(status=params["status"])
    priority_labels = dict(WorkOrder._meta.get_field("priority").choices)
    status_labels = dict(WorkOrder._meta.get_field("status").choices)
    table, done, overdue = [], 0, 0
    for order in orders:
        technician = order.assigned_to
        table.append([
            _local(order.created_at), order.title, order.machine.name,
            str(priority_labels.get(order.priority, order.priority)),
            str(status_labels.get(order.status, order.status)),
            (technician.get_full_name() or technician.username) if technician else "–",
            _local(order.scheduled_at), _local(order.completed_at),
        ])
        done += order.status == OrderStatus.DONE
        overdue += order.is_overdue
    return Report(
        title=_("Maintenance work orders"),
        subtitle=_period_text(params),
        sheet=_("Work orders"),
        headers=[_("Created"), _("Title"), _("Machine"), _("Priority"), _("Status"), _("Technician"),
                 _("Scheduled for"), _("Completed at")],
        rows=table,
        summary=[(_("Work orders"), len(table)), (_("Done"), done), (_("Overdue"), overdue)],
    )


BUILDERS = {
    ReportType.ENERGY: build_energy,
    ReportType.ANOMALIES: build_anomalies,
    ReportType.WORK_ORDERS: build_work_orders,
}

# Who may request each report. Operators see energy and anomalies only.
ALLOWED_ROLES = {
    ReportType.ENERGY: MONITOR_ROLES,
    ReportType.ANOMALIES: MONITOR_ROLES,
    ReportType.WORK_ORDERS: WORK_ROLES,
}


def format_value(value):
    """Text for the PDF: numbers with two decimals, dates in the active language."""
    if value is None or value == "":
        return "–"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return f"{value:,.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, datetime.datetime):
        return formats.date_format(value, "d M Y H:i")
    return str(value)
