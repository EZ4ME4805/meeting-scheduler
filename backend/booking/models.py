"""Hosts, their availability windows, and guest bookings."""
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.timezone import is_aware

from .validators import validate_timezone_name


class Host(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    slug = models.SlugField(max_length=80, unique=True)
    timezone = models.CharField(max_length=64, validators=[validate_timezone_name])
    duration_minutes = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(1)]
    )
    manage_token_hash = models.CharField(max_length=256, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        validate_timezone_name(self.timezone)
        if self.duration_minutes < 1:
            raise ValidationError({"duration_minutes": "Duration must be positive."})

    def __str__(self):
        return self.name


class AvailabilityRange(models.Model):
    """A weekly local-time window in the host's time zone."""
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="availability")
    day_of_week = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(6)]
    )
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["day_of_week", "start_time"]
        indexes = [models.Index(fields=["host", "day_of_week", "start_time"])]

    def clean(self):
        super().clean()
        errors = {}
        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                errors["end_time"] = "End must be after start."
            elif self.host_id and self.day_of_week is not None:
                overlaps = AvailabilityRange.objects.filter(
                    host_id=self.host_id,
                    day_of_week=self.day_of_week,
                    start_time__lt=self.end_time,
                    end_time__gt=self.start_time,
                )
                if self.pk:
                    overlaps = overlaps.exclude(pk=self.pk)
                if overlaps.exists():
                    errors["start_time"] = "Availability ranges cannot overlap."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.host} weekday {self.day_of_week}: {self.start_time} – {self.end_time}"


class BusyTime(models.Model):
    """A one-off local-time window when a host cannot take bookings."""
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="busy_times")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["date", "start_time"]
        indexes = [models.Index(fields=["host", "date", "start_time"])]

    def clean(self):
        super().clean()
        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                raise ValidationError({"end_time": "End must be after start."})
            overlaps = BusyTime.objects.filter(
                host_id=self.host_id,
                date=self.date,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                overlaps = overlaps.exclude(pk=self.pk)
            if overlaps.exists():
                raise ValidationError({"start_time": "Busy times cannot overlap."})

    def __str__(self):
        return f"{self.host} busy {self.date}: {self.start_time}-{self.end_time}"


class Booking(models.Model):
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="bookings")
    start_time_utc = models.DateTimeField()
    end_time_utc = models.DateTimeField()
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_time_utc"]
        constraints = [
            models.UniqueConstraint(
                fields=["host", "start_time_utc"], name="unique_host_booking_start"
            )
        ]
        indexes = [models.Index(fields=["host", "start_time_utc", "end_time_utc"])]

    def clean(self):
        super().clean()
        errors = {}
        if self.start_time_utc and not is_aware(self.start_time_utc):
            errors["start_time_utc"] = "A UTC offset is required."
        if self.end_time_utc and not is_aware(self.end_time_utc):
            errors["end_time_utc"] = "A UTC offset is required."
        if self.start_time_utc and self.end_time_utc:
            if self.end_time_utc <= self.start_time_utc:
                errors["end_time_utc"] = "End must be after start."
            elif self.host_id:
                overlaps = Booking.objects.filter(
                    host_id=self.host_id,
                    start_time_utc__lt=self.end_time_utc,
                    end_time_utc__gt=self.start_time_utc,
                )
                if self.pk:
                    overlaps = overlaps.exclude(pk=self.pk)
                if overlaps.exists():
                    errors["start_time_utc"] = "Booking overlaps an existing booking."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.host} booking at {self.start_time_utc}"
