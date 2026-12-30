"""HTTP endpoints for hosts, slots, and bookings."""
import secrets
from datetime import timezone as utc_timezone

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import AvailabilityRange, Booking, BusyTime, Host
from .serializers import (
    AvailabilityInputSerializer,
    BusyTimeInputSerializer,
    BookingCreateSerializer,
    BookingListSerializer,
    HostCreateSerializer,
    HostUpdateSerializer,
)
from .slot_generation import generate_slots
from .validators import host_local_time_to_utc

MANAGE_TOKEN_HEADER = "HTTP_X_MANAGE_TOKEN"


def _host_or_404(slug):
    try:
        return Host.objects.get(slug=slug)
    except Host.DoesNotExist as exc:
        raise Http404 from exc


def _authorized(request, host):
    token = request.META.get(MANAGE_TOKEN_HEADER, "")
    return bool(token and host.manage_token_hash and check_password(token, host.manage_token_hash))


def _host_public_data(host):
    return {
        "slug": host.slug,
        "name": host.name,
        "timezone": host.timezone,
        "duration_minutes": host.duration_minutes,
    }


class HostCollectionView(APIView):
    def post(self, request):
        serializer = HostCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = secrets.token_urlsafe(32)
        data = serializer.validated_data
        base_slug = slugify(data["name"])[:70] or "host"
        slug = base_slug
        suffix = 2
        while Host.objects.filter(slug=slug).exists():
            slug = f"{base_slug[:70 - len(str(suffix))]}-{suffix}"
            suffix += 1

        try:
            with transaction.atomic():
                host = Host(
                    name=data["name"],
                    email=data["email"],
                    slug=slug,
                    timezone=data["timezone"],
                    duration_minutes=data["duration_minutes"],
                    manage_token_hash=make_password(token),
                )
                host.full_clean()
                host.save()
                for row in data["availability"]:
                    rule = AvailabilityRange(host=host, **row)
                    rule.full_clean()
                    rule.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}, status=400)
        except IntegrityError:
            return Response({"detail": "Host could not be created; try again."}, status=409)

        return Response({**_host_public_data(host), "manage_token": token}, status=status.HTTP_201_CREATED)


class HostDetailView(APIView):
    def get(self, request, slug):
        return Response(_host_public_data(_host_or_404(slug)))

    def patch(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        serializer = HostUpdateSerializer(host, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for key, value in serializer.validated_data.items():
            setattr(host, key, value)
        try:
            host.full_clean()
            host.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}, status=400)
        return Response(_host_public_data(host))


class AvailabilityView(APIView):
    def get(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        return Response({
            "availability": [
                {
                    "day_of_week": rule.day_of_week,
                    "start_time": rule.start_time.isoformat(),
                    "end_time": rule.end_time.isoformat(),
                }
                for rule in host.availability.all()
            ]
        })

    def put(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        if not isinstance(request.data, list):
            return Response({"detail": "Send a list of weekly availability ranges."}, status=400)
        serializer = AvailabilityInputSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        rows = serializer.validated_data
        by_day = {}
        for row in rows:
            by_day.setdefault(row["day_of_week"], []).append(row)
        for day_rows in by_day.values():
            day_rows.sort(key=lambda row: row["start_time"])
            if any(current["start_time"] < previous["end_time"] for previous, current in zip(day_rows, day_rows[1:])):
                return Response({"detail": "Availability ranges cannot overlap."}, status=400)

        with transaction.atomic():
            host.availability.all().delete()
            for row in rows:
                rule = AvailabilityRange(host=host, **row)
                rule.full_clean()
                rule.save()
        return Response({"availability": rows})


def _busy_time_data(busy_time):
    return {
        "id": busy_time.pk,
        "date": busy_time.date.isoformat(),
        "start_time": busy_time.start_time.isoformat(),
        "end_time": busy_time.end_time.isoformat(),
    }


class BusyTimeListCreateView(APIView):
    def get(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        return Response({"busy_times": [_busy_time_data(row) for row in host.busy_times.all()]})

    def post(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        serializer = BusyTimeInputSerializer(data=request.data, context={"host": host})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                busy_time = BusyTime(host=host, **serializer.validated_data)
                busy_time.full_clean()
                busy_time.save()
                zone = ZoneInfo(host.timezone)
                blocked_start = host_local_time_to_utc(busy_time.date, busy_time.start_time, zone)
                blocked_end = host_local_time_to_utc(busy_time.date, busy_time.end_time, zone)
                booking_count = host.bookings.filter(
                    start_time_utc__lt=blocked_end,
                    end_time_utc__gt=blocked_start,
                ).count()
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            return Response({"detail": detail}, status=400)
        warning = (
            f"This busy time overlaps {booking_count} existing booking(s). They remain booked."
            if booking_count else ""
        )
        return Response(
            {"busy_time": _busy_time_data(busy_time), "overlapping_bookings": booking_count, "warning": warning},
            status=201,
        )


class BusyTimeDetailView(APIView):
    def delete(self, request, slug, busy_id):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        busy_time = host.busy_times.filter(pk=busy_id).first()
        if busy_time is None:
            raise Http404
        busy_time.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SlotListView(APIView):
    def get(self, request, slug):
        host = _host_or_404(slug)
        guest_timezone = request.query_params.get("timezone", host.timezone)
        try:
            ZoneInfo(guest_timezone)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            return Response({"detail": "Enter a valid IANA time zone."}, status=400)
        slots = generate_slots(host, guest_timezone, timezone.now())
        return Response(
            {
                "timezone": guest_timezone,
                "slots": [
                    {
                        "start_time_utc": slot["start_time_utc"].isoformat().replace("+00:00", "Z"),
                        "end_time_utc": slot["end_time_utc"].isoformat().replace("+00:00", "Z"),
                    }
                    for slot in slots
                ],
            }
        )


class BookingListCreateView(APIView):
    def get(self, request, slug):
        host = _host_or_404(slug)
        if not _authorized(request, host):
            return Response({"detail": "A valid manage token is required."}, status=401)
        return Response(BookingListSerializer(host.bookings.all(), many=True).data)

    def post(self, request, slug):
        host = _host_or_404(slug)
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        requested_start = serializer.validated_data["start_time_utc"]
        guest_timezone = request.query_params.get("timezone", host.timezone)
        try:
            ZoneInfo(guest_timezone)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            return Response({"detail": "Enter a valid IANA time zone."}, status=400)

        try:
            with transaction.atomic():
                # This is the same generator used by GET slots, and SQLite
                # enters this block with an IMMEDIATE write transaction.
                current_slots = generate_slots(host, guest_timezone, timezone.now())
                selected = next(
                    (slot for slot in current_slots if slot["start_time_utc"] == requested_start),
                    None,
                )
                if selected is None:
                    return Response({"detail": "That time is no longer an available slot."}, status=409)

                booking = Booking(
                    host=host,
                    start_time_utc=selected["start_time_utc"],
                    end_time_utc=selected["end_time_utc"],
                    guest_name=serializer.validated_data["guest_name"],
                    guest_email=serializer.validated_data["guest_email"],
                )
                try:
                    booking.full_clean()
                except DjangoValidationError as exc:
                    if "overlap" in str(exc).lower():
                        return Response({"detail": "That time conflicts with an existing booking."}, status=409)
                    return Response({"detail": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}, status=400)
                booking.save()
        except IntegrityError:
            # Keep this handler outside atomic so the transaction is rolled back.
            return Response({"detail": "That time was just booked."}, status=409)

        return Response(
            {
                "start_time_utc": booking.start_time_utc.isoformat().replace("+00:00", "Z"),
                "end_time_utc": booking.end_time_utc.isoformat().replace("+00:00", "Z"),
                "guest_name": booking.guest_name,
            },
            status=status.HTTP_201_CREATED,
        )
