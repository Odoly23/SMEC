from django.db import transaction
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

from .models import Reading
from .serializers import MAX_BATCH, ReadingItemSerializer
from .services import date_range_from_request, mark_device_seen
from .views import MONITOR_ROLES

MAX_CHART_POINTS = 5000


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
        serial = request.headers.get("X-Device-Serial", "")
        key = request.headers.get("X-Device-Key", "")
        device = Device.objects.filter(serial_number=serial).first() if serial else None
        # Same answer for unknown serial and wrong key: do not reveal which one failed.
        if device is None or not device.check_api_key(key):
            return Response({"detail": _("Invalid device credentials.")}, status=status.HTTP_401_UNAUTHORIZED)
        if device.status == DeviceStatus.DISABLED:
            return Response({"detail": _("This device is disabled.")}, status=status.HTTP_403_FORBIDDEN)

        items = request.data.get("readings") if isinstance(request.data, dict) else None
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_BATCH:
            return Response(
                {"detail": _("Send a list named readings with 1 to %(max)s items.") % {"max": MAX_BATCH}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sensors = {s.sensor_type: s for s in device.sensors.filter(is_active=True)}
        to_store, rejected = [], []
        for index, raw in enumerate(items):
            item = ReadingItemSerializer(data=raw)
            if not item.is_valid():
                rejected.append({"index": index, "errors": item.errors})
                continue
            data = item.validated_data
            sensor = sensors.get(data["sensor_type"])
            if sensor is None:
                rejected.append({"index": index, "errors": {
                    "sensor_type": [_("No active sensor of this type on this device.")]
                }})
                continue
            to_store.append(Reading(
                sensor=sensor,
                measured_at=data["measured_at"],
                # Apply the sensor's calibration offset once, at ingestion time.
                value=data["value"] + sensor.calibration_offset,
                quality=data["quality"],
            ))

        with transaction.atomic():
            if to_store:
                # ignore_conflicts: a repeated (sensor, time) from a device retry is skipped.
                Reading.objects.bulk_create(to_store, batch_size=500, ignore_conflicts=True)
            mark_device_seen(device)

        return Response({
            "received": len(items),
            "accepted": len(to_store),  # duplicates of stored readings are skipped silently
            "rejected": rejected,
        }, status=status.HTTP_200_OK)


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
