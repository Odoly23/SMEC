import datetime

from rest_framework import status
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from machines.models import Machine
from monitoring.views import MONITOR_ROLES
from users.permissions import HasRole

from .analytics import MODEL_VERSION, backtest_mape, current_hour_start, hourly_values
from .models import Forecast

ACTUAL_HOURS = 72
BACKTEST_DAYS = 7


class ForecastSeriesAPI(APIView):
    """Chart data for one machine: the last 72 hours (measured) and the next hours (forecast)."""

    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated, HasRole]
    allowed_roles = MONITOR_ROLES

    def get(self, request, format=None):
        machine = Machine.objects.filter(pk=request.GET.get("machine")).first()
        if machine is None:
            return Response({"detail": "Unknown machine."}, status=status.HTTP_404_NOT_FOUND)
        now_hour = current_hour_start()
        actual_start = now_hour - datetime.timedelta(hours=ACTUAL_HOURS)
        measured = hourly_values(machine, actual_start, now_hour + datetime.timedelta(hours=1))
        forecast = (
            Forecast.objects.filter(machine=machine, model_version=MODEL_VERSION, target_start__gte=now_hour)
            .order_by("target_start")
            .values_list("target_start", "predicted_kwh")
        )
        mape = backtest_mape(machine, now_hour - datetime.timedelta(days=BACKTEST_DAYS), now_hour)
        return Response({
            "machine": machine.name,
            "unit": "kWh",
            "actual": [[int(h.timestamp() * 1000), float(v)] for h, v in sorted(measured.items())],
            "forecast": [[int(h.timestamp() * 1000), float(v)] for h, v in forecast],
            "model_version": MODEL_VERSION,
            "accuracy_percent": None if mape is None else float(mape),
            "accuracy_days": BACKTEST_DAYS,
        })
