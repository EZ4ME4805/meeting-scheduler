"""Build bookable UTC slots from weekly host-local availability rules."""
from datetime import datetime, time, timedelta, timezone as utc_timezone
from zoneinfo import ZoneInfo

from django.utils.timezone import is_aware

from .models import Booking

SLOT_WINDOW_DAYS = 14


def _valid_local_time(local_value, zone):
    """Return the first local occurrence, or None for a spring-forward gap."""
    candidate = local_value.replace(tzinfo=zone, fold=0)
    # zoneinfo accepts nonexistent times, so verify by converting through UTC.
    round_trip = candidate.astimezone(utc_timezone.utc).astimezone(zone)
    if round_trip.replace(tzinfo=None) != local_value:
        return None
    return candidate


def generate_slots(host, guest_timezone, now):
    """Return future slots in the guest's next 14 local dates as UTC datetimes."""
    if not is_aware(now):
        raise ValueError("now must include a time zone")

    host_zone = ZoneInfo(host.timezone)
    guest_zone = ZoneInfo(guest_timezone)
    guest_today = now.astimezone(guest_zone).date()
    window_start_local = datetime.combine(guest_today, time.min, guest_zone)
    window_end_local = datetime.combine(
        guest_today + timedelta(days=SLOT_WINDOW_DAYS), time.min, guest_zone
    )
    window_start_utc = window_start_local.astimezone(utc_timezone.utc)
    window_end_utc = window_end_local.astimezone(utc_timezone.utc)

    # A few IANA zones differ by more than 24 hours across the date line.
    first_date = guest_today - timedelta(days=2)
    last_date = guest_today + timedelta(days=SLOT_WINDOW_DAYS + 1)
    rules = list(host.availability.all())
    duration = timedelta(minutes=host.duration_minutes)
    now_utc = now.astimezone(utc_timezone.utc)
    candidates = []

    day = first_date
    while day <= last_date:
        for rule in rules:
            if rule.day_of_week != day.weekday():
                continue
            local_start = datetime.combine(day, rule.start_time)
            local_end = datetime.combine(day, rule.end_time)
            candidate = local_start
            while candidate + duration <= local_end:
                aware_start = _valid_local_time(candidate, host_zone)
                if aware_start is not None:
                    start_utc = aware_start.astimezone(utc_timezone.utc)
                    end_utc = start_utc + duration
                    if (
                        window_start_utc <= start_utc < window_end_utc
                        and start_utc > now_utc
                    ):
                        candidates.append((start_utc, end_utc))
                candidate += duration
        day += timedelta(days=1)

    # Hide any candidate that intersects an existing booking, including when
    # the host changes the duration after a booking was made.
    existing = list(
        Booking.objects.filter(
            host=host,
            start_time_utc__lt=window_end_utc,
            end_time_utc__gt=window_start_utc,
        ).values_list("start_time_utc", "end_time_utc")
    )
    return [
        {"start_time_utc": start, "end_time_utc": end}
        for start, end in candidates
        if not any(start < booked_end and end > booked_start for booked_start, booked_end in existing)
    ]
