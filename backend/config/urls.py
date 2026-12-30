"""Root URL routes."""
from django.urls import path

from booking.views import (
    AvailabilityView,
    BusyTimeDetailView,
    BusyTimeListCreateView,
    BookingListCreateView,
    HostCollectionView,
    HostDetailView,
    SlotListView,
)

urlpatterns = [
    path("api/hosts/", HostCollectionView.as_view(), name="host-create"),
    path("api/hosts/<slug:slug>/", HostDetailView.as_view(), name="host-detail"),
    path("api/hosts/<slug:slug>/availability/", AvailabilityView.as_view(), name="host-availability"),
    path("api/hosts/<slug:slug>/busy-times/", BusyTimeListCreateView.as_view(), name="host-busy-times"),
    path("api/hosts/<slug:slug>/busy-times/<int:busy_id>/", BusyTimeDetailView.as_view(), name="host-busy-time-detail"),
    path("api/hosts/<slug:slug>/slots/", SlotListView.as_view(), name="host-slots"),
    path("api/hosts/<slug:slug>/bookings/", BookingListCreateView.as_view(), name="host-bookings"),
]

