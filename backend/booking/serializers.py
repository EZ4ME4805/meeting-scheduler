"""Small serializers for the public and host-only API endpoints."""
from datetime import timezone as utc_timezone
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import AvailabilityRange, Booking, Host
from .validators import host_local_time_to_utc, parse_aware_datetime


class AvailabilityInputSerializer(serializers.Serializer):
    day_of_week = serializers.IntegerField(min_value=0, max_value=6)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": "End must be after start."})
        return attrs


class BusyTimeInputSerializer(serializers.Serializer):
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": "End must be after start."})
        host = self.context["host"]
        zone = ZoneInfo(host.timezone)
        if any(
            host_local_time_to_utc(attrs["date"], attrs[key], zone) is None
            for key in ("start_time", "end_time")
        ):
            raise serializers.ValidationError("That local time does not exist on this date in the host time zone.")
        return attrs


class HostCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    timezone = serializers.CharField(max_length=64)
    duration_minutes = serializers.IntegerField(min_value=1, max_value=240, default=30)
    availability = AvailabilityInputSerializer(many=True, required=False, default=list)

    def validate_availability(self, rows):
        by_day = {}
        for row in rows:
            by_day.setdefault(row["day_of_week"], []).append(row)
        for day_rows in by_day.values():
            day_rows.sort(key=lambda row: row["start_time"])
            for previous, current in zip(day_rows, day_rows[1:]):
                if current["start_time"] < previous["end_time"]:
                    raise serializers.ValidationError("Availability ranges cannot overlap.")
        return rows


class HostUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Host
        fields = ["name", "email", "timezone", "duration_minutes"]


class BookingCreateSerializer(serializers.Serializer):
    # Keep this as text so a naive value cannot be silently treated as UTC.
    start_time_utc = serializers.CharField()
    guest_name = serializers.CharField(max_length=120)
    guest_email = serializers.EmailField()

    def validate_start_time_utc(self, value):
        try:
            return parse_aware_datetime(value).astimezone(utc_timezone.utc)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class BookingListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ["start_time_utc", "end_time_utc", "guest_name", "guest_email"]

