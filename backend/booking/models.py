"""Hosts, their availability windows, and guest bookings."""
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.timezone import is_aware

from .validators import validate_timezone_name


class Host(models.Model):
    name = models.CharField(max_length=120)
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
    """A concrete open interval; timestamps are stored as timezone-aware UTC."""
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="availability")
    start_time_utc = models.DateTimeField()
    end_time_utc = models.DateTimeField()

    class Meta:
        ordering = ["start_time_utc"]
        indexes = [models.Index(fields=["host", "start_time_utc"])]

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
                overlaps = AvailabilityRange.objects.filter(
                    host_id=self.host_id,
                    start_time_utc__lt=self.end_time_utc,
                    end_time_utc__gt=self.start_time_utc,
                )
                if self.pk:
                    overlaps = overlaps.exclude(pk=self.pk)
                if overlaps.exists():
                    errors["start_time_utc"] = "Availability ranges cannot overlap."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.host}: {self.start_time_utc} – {self.end_time_utc}"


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
