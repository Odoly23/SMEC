import datetime

from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import serializers

from iot.models import SensorType

from .models import Quality

MAX_BATCH = 500
MAX_CLOCK_SKEW = datetime.timedelta(minutes=5)


class ReadingItemSerializer(serializers.Serializer):
    sensor_type = serializers.ChoiceField(choices=SensorType.choices)
    measured_at = serializers.CharField(max_length=40)
    value = serializers.DecimalField(max_digits=16, decimal_places=4)
    quality = serializers.ChoiceField(choices=Quality.choices, default=Quality.GOOD)

    def validate_measured_at(self, raw):
        try:
            parsed = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            parsed = None
        if parsed is None or parsed.tzinfo is None:
            raise serializers.ValidationError(
                _("Use ISO 8601 with a time zone, for example 2026-12-23T10:00:00Z.")
            )
        if parsed > timezone.now() + MAX_CLOCK_SKEW:
            raise serializers.ValidationError(_("The measurement time is in the future."))
        return parsed
