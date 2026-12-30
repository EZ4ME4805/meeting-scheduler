"""Input validators shared by models and API serializers."""
from datetime import datetime, timezone as utc_timezone

from django.core.exceptions import ValidationError
from django.utils.timezone import is_aware


def parse_aware_datetime(value):
    """Parse an ISO datetime only when its text includes an explicit UTC offset."""
    if isinstance(value, datetime):
        if not is_aware(value):
            raise ValidationError("A UTC offset is required.")
        return value

    if not isinstance(value, str):
        raise ValidationError("Enter a date and time with a UTC offset.")

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("Enter a valid ISO date and time.") from exc

    if not is_aware(parsed):
        raise ValidationError("A UTC offset is required.")
    return parsed


def validate_timezone_name(value):
    """Reject names that are not available in the IANA time-zone database."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise ValidationError("Enter a valid IANA time zone.") from exc


def host_local_time_to_utc(day, clock, zone):
    """Convert a host-local wall time, rejecting spring-forward gaps."""
    local_value = datetime.combine(day, clock)
    candidate = local_value.replace(tzinfo=zone, fold=0)
    if candidate.astimezone(utc_timezone.utc).astimezone(zone).replace(tzinfo=None) != local_value:
        return None
    return candidate.astimezone(utc_timezone.utc)
