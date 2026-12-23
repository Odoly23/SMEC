from collections import defaultdict

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import status
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from iot.models import Device, DeviceStatus, Sensor
from users.permissions import HasRole

from .energy import local_floor
from .ingest import ingest_readings
from .models import EnergySummary, PeriodType, Reading
from .serializers import MAX_BATCH
from .services import date_range_from_request
from .views import MONITOR_ROLES, energy_totals

MAX_CHART_POINTS = 5000


def authenticate_device(request):
    """Return (device, None) when the device headers are valid, else (None, error response).

    Same answer for an unknown serial and a wrong key, so the API does not reveal which one failed.
    """
    serial = request.headers.get("X-Device-Serial", "")
    key = request.headers.get("X-Device-Key", "")
    device = Device.objects.filter(serial_number=serial).first() if serial else None
    if device is None or not device.check_api_key(key):
        return None, Response({"detail": _("Invalid device credentials.")}, status=status.HTTP_401_UNAUTHORIZED)
    if device.status == DeviceStatus.DISABLED:
        return None, Response({"detail": _("This device is disabled.")}, status=status.HTTP_403_FORBIDDEN)
    return device, None


class DeviceSensorsAPI(APIView):
    """A device asks which sensors are active for it (used by the simulator and real devices)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, format=None):
        device, error = authenticate_device(request)
        if error:
            return error
        sensors = device.sensors.filter(is_active=True).order_by("sensor_type")
        return Response({"sensors": [
            {"sensor_type": s.sensor_type, "unit": s.unit} for s in sensors
        ]})


class DeviceReadingsAPI(APIView):
    """Devices send readings here.

    Headers: X-Device-Serial and X-Device-Key (from the device page).
    Body: {"readings": [{"sensor_type": "voltage", "measured_at": "2026-12-23T10:00:00Z",
                         "value": 220.5, "quality": "good"}, ...]}  (1 to 500 items)
    """

    # Devices do not use sessions or CSRF; the device key is the credential.
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, format=None):
        device, error = authenticate_device(request)
        if error:
            return error

        items = request.data.get("readings") if isinstance(request.data, dict) else None
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_BATCH:
            return Response(
                {"detail": _("Send a list named readings with 1 to %(max)s items.") % {"max": MAX_BATCH}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = ingest_readings(device, items)
        return Response(result, status=status.HTTP_200_OK)


class SensorSeriesAPI(APIView):
    """Data for the Highcharts line chart on the sensor page."""

    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated, HasRole]
    allowed_roles = MONITOR_ROLES

    def get(self, request, pk, format=None):
        sensor = get_object_or_404(Sensor, pk=pk)
        _from, _to, start, end = date_range_from_request(request)
        rows = list(
            Reading.objects.filter(sensor=sensor, measured_at__gte=start, measured_at__lt=end)
            .order_by("measured_at")
            .values_list("measured_at", "value")[: MAX_CHART_POINTS + 1]
        )
        truncated = len(rows) > MAX_CHART_POINTS
        # Highcharts datetime axis expects [milliseconds since epoch, value] pairs.
        points = [[int(measured.timestamp() * 1000), float(value)] for measured, value in rows[:MAX_CHART_POINTS]]
        return Response({
            "label": sensor.get_sensor_type_display(),
            "unit": sensor.unit,
            "truncated": truncated,
            "series": [{"name": f"{sensor.get_sensor_type_display()} ({sensor.unit})", "data": points}],
        })


class EnergySeriesAPI(APIView):
    """Energy per machine (for the column chart) and per local day (for the line chart)."""

    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated, HasRole]
    allowed_roles = MONITOR_ROLES

    def get(self, request, format=None):
        _from, _to, start, end = date_range_from_request(request)
        machines = [
            {"name": f"{row['machine__name']} ({row['machine__building__name']})", "kwh": float(row["kwh"])}
            for row in energy_totals(start, end)
        ]
        daily = defaultdict(float)
        hours = EnergySummary.objects.filter(
            period_type=PeriodType.HOUR, period_start__gte=start, period_start__lt=end
        ).values_list("period_start", "energy_kwh")
        for hour_start, kwh in hours:
            daily[local_floor(hour_start, PeriodType.DAY)] += float(kwh)
        return Response({
            "unit": "kWh",
            "machines": machines,
            "daily": [[int(day.timestamp() * 1000), round(value, 4)] for day, value in sorted(daily.items())],
        })
