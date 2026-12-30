"""API and slot generation tests for the weekly booking rules."""
import secrets
from datetime import date, datetime, time, timedelta, timezone as utc_timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import AvailabilityRange, Booking, BusyTime, Host
from .slot_generation import generate_slots


class BookingFixture(TestCase):
    def make_host(
        self, *, duration=30, name="Test Host", email="host@example.com",
        slug="test-host", tz="America/New_York", manage_token=None,
    ):
        manage_token = manage_token or secrets.token_urlsafe(32)
        host = Host(
            name=name,
            email=email,
            slug=slug,
            timezone=tz,
            duration_minutes=duration,
            manage_token_hash=make_password(manage_token),
        )
        host.full_clean()
        host.save()
        return host

    def add_rule(self, host, weekday, start, end):
        rule = AvailabilityRange(
            host=host,
            day_of_week=weekday,
            start_time=time.fromisoformat(start),
            end_time=time.fromisoformat(end),
        )
        rule.full_clean()
        rule.save()
        return rule

    def post_booking(self, start, *, guest_email="guest@example.com", guest_name="Guest"):
        return self.client.post(
            "/api/hosts/test-host/bookings/?timezone=America%2FNew_York",
            {
                "start_time_utc": start,
                "guest_name": guest_name,
                "guest_email": guest_email,
            },
            format="json",
        )


class SlotGenerationTests(BookingFixture):
    def test_spring_forward_skips_nonexistent_local_times(self):
        host = self.make_host()
        self.add_rule(host, 6, "01:00", "04:00")
        now = datetime(2027, 3, 14, 0, 0, tzinfo=ZoneInfo("America/New_York"))

        slots = generate_slots(host, "America/New_York", now)
        local_starts = [slot["start_time_utc"].astimezone(ZoneInfo(host.timezone)) for slot in slots]
        day_starts = [stamp for stamp in local_starts if stamp.date() == date(2027, 3, 14)]

        self.assertTrue(day_starts)
        self.assertTrue(all(stamp.hour != 2 for stamp in day_starts))

    def test_fall_back_uses_first_occurrence(self):
        host = self.make_host()
        self.add_rule(host, 6, "01:00", "02:00")
        now = datetime(2027, 11, 7, 0, 0, tzinfo=ZoneInfo("America/New_York"))

        slots = generate_slots(host, "America/New_York", now)
        repeated = [
            slot["start_time_utc"].astimezone(ZoneInfo(host.timezone))
            for slot in slots
            if slot["start_time_utc"].astimezone(ZoneInfo(host.timezone)).date() == date(2027, 11, 7)
            and slot["start_time_utc"].astimezone(ZoneInfo(host.timezone)).hour == 1
        ]

        self.assertEqual(len(repeated), 2)
        self.assertTrue(all(stamp.fold == 0 for stamp in repeated))
        self.assertEqual({stamp.utcoffset() for stamp in repeated}, {timedelta(hours=-4)})

    def test_past_slots_are_hidden_and_guest_window_has_date_buffer(self):
        host = self.make_host(tz="Pacific/Kiritimati")
        self.add_rule(host, 0, "00:00", "01:00")
        now = datetime(2027, 1, 4, 0, 15, tzinfo=ZoneInfo("America/Adak"))

        slots = generate_slots(host, "America/Adak", now)

        self.assertTrue(all(slot["start_time_utc"] > now.astimezone(utc_timezone.utc) for slot in slots))
        self.assertTrue(all(slot["start_time_utc"] < (now.astimezone(utc_timezone.utc) + timedelta(days=15)) for slot in slots))

    def test_two_day_buffer_when_host_is_ahead_of_guest(self):
        guest_zone = ZoneInfo("Pacific/Pago_Pago")
        now = datetime(2027, 1, 4, 22, 30, tzinfo=guest_zone)
        guest_today = now.date()
        host_slot_date = guest_today + timedelta(days=15)
        host = self.make_host(tz="Pacific/Kiritimati")
        self.add_rule(host, host_slot_date.weekday(), "00:30", "01:00")

        slots = generate_slots(host, "Pacific/Pago_Pago", now)
        guest_starts = [slot["start_time_utc"].astimezone(guest_zone) for slot in slots]

        self.assertIn(
            datetime.combine(guest_today + timedelta(days=13), time(23, 30), guest_zone),
            guest_starts,
        )

    def test_two_day_buffer_when_host_is_behind_guest(self):
        guest_zone = ZoneInfo("Pacific/Kiritimati")
        now = datetime(2027, 1, 4, 0, 15, tzinfo=guest_zone)
        guest_today = now.date()
        host_slot_date = guest_today - timedelta(days=2)
        host = self.make_host(tz="Pacific/Pago_Pago", duration=15)
        self.add_rule(host, host_slot_date.weekday(), "23:30", "23:59")

        slots = generate_slots(host, "Pacific/Kiritimati", now)
        guest_starts = [slot["start_time_utc"].astimezone(guest_zone) for slot in slots]

        self.assertIn(
            datetime.combine(guest_today, time(0, 30), guest_zone),
            guest_starts,
        )

    def test_bookings_hide_every_overlapping_slot_after_duration_change(self):
        host = self.make_host(duration=60)
        self.add_rule(host, 6, "09:00", "11:00")
        start = datetime(2027, 3, 14, 9, 0, tzinfo=ZoneInfo(host.timezone)).astimezone(utc_timezone.utc)
        Booking.objects.create(
            host=host,
            start_time_utc=start,
            end_time_utc=start + timedelta(minutes=60),
            guest_name="Guest",
            guest_email="guest@example.com",
        )
        host.duration_minutes = 30
        host.save()
        now = datetime(2027, 3, 1, tzinfo=utc_timezone.utc)

        slots = generate_slots(host, host.timezone, now)

        local = [slot["start_time_utc"].astimezone(ZoneInfo(host.timezone)) for slot in slots]
        self.assertFalse(any(stamp.date() == date(2027, 3, 14) and stamp.hour == 9 for stamp in local))


class BookingApiTests(BookingFixture):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.manage_token = secrets.token_urlsafe(32)
        self.host = self.make_host(manage_token=self.manage_token)
        self.add_rule(self.host, 6, "09:00", "11:00")
        self.now = datetime(2027, 3, 1, 12, 0, tzinfo=utc_timezone.utc)

    def test_past_slot_is_rejected(self):
        past = datetime(2027, 2, 28, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            response = self.post_booking(past)
        self.assertEqual(response.status_code, 409)

    def test_made_up_slot_is_rejected(self):
        made_up = datetime(2027, 3, 7, 8, 15, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            response = self.post_booking(made_up)
        self.assertEqual(response.status_code, 409)

    def test_slots_endpoint_uses_shared_generator(self):
        with patch("booking.views.timezone.now", return_value=self.now):
            response = self.client.get(
                "/api/hosts/test-host/slots/?timezone=America%2FNew_York"
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn("2027-03-07T14:00:00Z", [slot["start_time_utc"] for slot in response.data["slots"]])

    def test_slots_endpoint_rejects_invalid_timezone(self):
        response = self.client.get("/api/hosts/test-host/slots/?timezone=Not_A_Zone")
        self.assertEqual(response.status_code, 400)

    def test_start_without_offset_is_rejected(self):
        response = self.post_booking("2027-03-07T09:00:00")
        self.assertEqual(response.status_code, 400)

    def test_invalid_email_is_rejected(self):
        response = self.post_booking(
            "2027-03-07T09:00:00-05:00", guest_email="not-an-email"
        )
        self.assertEqual(response.status_code, 400)

    def test_double_booking_is_rejected(self):
        start = datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            first = self.post_booking(start)
            second = self.post_booking(start)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)

    def test_booking_overlap_is_rejected_after_duration_changes(self):
        self.host.duration_minutes = 60
        self.host.save()
        first_start = datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        next_start = datetime(2027, 3, 7, 9, 30, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            first = self.post_booking(first_start)
        self.assertEqual(first.status_code, 201)

        self.host.duration_minutes = 30
        self.host.save()
        with patch("booking.views.timezone.now", return_value=self.now):
            overlapping = self.post_booking(next_start)
        self.assertEqual(overlapping.status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)

    def test_booking_list_requires_token_and_public_response_hides_email(self):
        start = datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            created = self.post_booking(start)
        self.assertNotIn("guest_email", created.data)
        self.assertEqual(self.client.get("/api/hosts/test-host/bookings/").status_code, 401)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        listed = self.client.get("/api/hosts/test-host/bookings/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data[0]["guest_email"], "guest@example.com")

    def test_availability_update_requires_token_and_rejects_overlap(self):
        url = "/api/hosts/test-host/availability/"
        rows = [
            {"day_of_week": 0, "start_time": "09:00", "end_time": "10:00"},
            {"day_of_week": 0, "start_time": "09:30", "end_time": "10:30"},
        ]
        self.assertEqual(self.client.put(url, rows, format="json").status_code, 401)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        self.assertEqual(self.client.put(url, rows, format="json").status_code, 400)

    def test_availability_read_requires_token(self):
        url = "/api/hosts/test-host/availability/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["availability"][0]["day_of_week"], 6)

    def test_busy_time_endpoints_require_manage_token(self):
        url = "/api/hosts/test-host/busy-times/"
        payload = {"date": "2027-03-07", "start_time": "14:00", "end_time": "15:00"}
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.post(url, payload, format="json").status_code, 401)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        created = self.client.post(url, payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["busy_time"]["date"], "2027-03-07")
        listed = self.client.get(url)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data["busy_times"]), 1)
        self.client.credentials()
        self.assertEqual(self.client.delete(f"{url}{created.data['busy_time']['id']}/").status_code, 401)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        removed = self.client.delete(f"{url}{created.data['busy_time']['id']}/")
        self.assertEqual(removed.status_code, 204)

    def test_busy_time_hides_only_overlapping_slots_on_its_date(self):
        BusyTime.objects.create(
            host=self.host,
            date=date(2027, 3, 7),
            start_time=time(9, 0),
            end_time=time(10, 0),
        )

        slots = generate_slots(self.host, "America/New_York", self.now)
        starts = [slot["start_time_utc"].astimezone(ZoneInfo(self.host.timezone)) for slot in slots]

        self.assertNotIn(datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)), starts)
        self.assertNotIn(datetime(2027, 3, 7, 9, 30, tzinfo=ZoneInfo(self.host.timezone)), starts)
        self.assertIn(datetime(2027, 3, 7, 10, 0, tzinfo=ZoneInfo(self.host.timezone)), starts)
        self.assertIn(datetime(2027, 3, 14, 9, 0, tzinfo=ZoneInfo(self.host.timezone)), starts)

    def test_booking_in_busy_time_is_rejected(self):
        BusyTime.objects.create(
            host=self.host,
            date=date(2027, 3, 7),
            start_time=time(9, 0),
            end_time=time(10, 0),
        )
        start = datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()

        with patch("booking.views.timezone.now", return_value=self.now):
            response = self.post_booking(start)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(Booking.objects.count(), 0)

    def test_busy_time_warns_about_bookings_without_cancelling_them(self):
        start = datetime(2027, 3, 7, 9, 0, tzinfo=ZoneInfo(self.host.timezone)).isoformat()
        with patch("booking.views.timezone.now", return_value=self.now):
            booked = self.post_booking(start)
        self.assertEqual(booked.status_code, 201)
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)

        response = self.client.post(
            "/api/hosts/test-host/busy-times/",
            {"date": "2027-03-07", "start_time": "09:00", "end_time": "10:00"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["overlapping_bookings"], 1)
        self.assertIn("remain booked", response.data["warning"])
        self.assertEqual(Booking.objects.count(), 1)

    def test_overlapping_and_nonexistent_busy_times_are_rejected(self):
        self.client.credentials(HTTP_X_MANAGE_TOKEN=self.manage_token)
        url = "/api/hosts/test-host/busy-times/"
        first = self.client.post(
            url,
            {"date": "2027-03-07", "start_time": "14:00", "end_time": "15:00"},
            format="json",
        )
        overlap = self.client.post(
            url,
            {"date": "2027-03-07", "start_time": "14:30", "end_time": "15:30"},
            format="json",
        )
        nonexistent = self.client.post(
            url,
            {"date": "2027-03-14", "start_time": "02:00", "end_time": "03:00"},
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(overlap.status_code, 400)
        self.assertEqual(nonexistent.status_code, 400)

    def test_host_email_is_required_validated_and_private(self):
        base = {
            "name": "New Host",
            "timezone": "America/New_York",
            "duration_minutes": 30,
            "availability": [],
        }
        missing = self.client.post("/api/hosts/", base, format="json")
        invalid = self.client.post("/api/hosts/", {**base, "email": "not-email"}, format="json")
        created = self.client.post(
            "/api/hosts/", {**base, "email": "new-host@example.com"}, format="json"
        )
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(created.status_code, 201)
        self.assertNotIn("email", created.data)
        public_host = self.client.get(f"/api/hosts/{created.data['slug']}/")
        self.assertNotIn("email", public_host.data)

    def test_failed_availability_save_rolls_back_host_creation(self):
        payload = {
            "name": "Atomic Host",
            "email": "atomic@example.com",
            "timezone": "America/New_York",
            "duration_minutes": 30,
            "availability": [
                {"day_of_week": 2, "start_time": "14:00", "end_time": "17:00"}
            ],
        }
        with patch.object(AvailabilityRange, "save", side_effect=IntegrityError("range insert failed")):
            response = self.client.post("/api/hosts/", payload, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertFalse(Host.objects.filter(slug="atomic-host").exists())
