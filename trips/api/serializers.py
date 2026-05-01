from __future__ import annotations

from django.conf import settings
from rest_framework import serializers


class TripPlanRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=255)
    finish = serializers.CharField(max_length=255)
    tank_range_miles = serializers.IntegerField(min_value=50, max_value=1000, required=False, default=settings.FUEL_DEFAULT_RANGE_MILES)
    mpg = serializers.IntegerField(min_value=1, max_value=50, required=False, default=settings.FUEL_DEFAULT_MPG)
    starting_fuel_percent = serializers.IntegerField(min_value=1, max_value=100, required=False, default=100)

    def validate(self, attrs: dict) -> dict:
        start = attrs["start"].strip()
        finish = attrs["finish"].strip()
        if not start or not finish:
            raise serializers.ValidationError("Start and finish are required.")
        if start.lower() == finish.lower():
            raise serializers.ValidationError("Start and finish must be different locations.")
        attrs["start"] = start
        attrs["finish"] = finish
        return attrs

