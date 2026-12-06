"""ПР15: форма бронирования BookingForm и её бизнес-правила.

Форма проверяется напрямую, без HTTP-запросов. Владельца в форме нет: его назначает
представление (см. test_views.py), поэтому в данных формы только фестиваль и площадка.
Дата бронирования берётся у фестиваля.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.forms import BookingForm
from festivals.models import Festival


def form_for(festival, venue, **kwargs):
    return BookingForm(data={"festival": festival.pk, "venue": venue.pk}, **kwargs)


@pytest.fixture
def past_festival(organizer):
    return Festival.objects.create(
        name="Прошедший фестиваль",
        date=timezone.localdate() - timedelta(days=1),
        expected_attendees=10,
        organizer=organizer,
    )


def test_form_contains_only_festival_and_venue():
    assert list(BookingForm().fields) == ["festival", "venue"]


def test_form_accepts_valid_data(festival, venue):
    form = form_for(festival, venue)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["festival"] == festival
    assert form.cleaned_data["venue"] == venue


def test_form_rejects_past_date(past_festival, venue):
    form = form_for(past_festival, venue)
    assert not form.is_valid()
    assert "festival" in form.errors


def test_form_accepts_today(organizer, venue):
    today_festival = Festival.objects.create(
        name="Сегодня", date=timezone.localdate(), expected_attendees=10, organizer=organizer
    )
    assert form_for(today_festival, venue).is_valid()


def test_form_rejects_occupied_venue(booking):
    """Площадка занята активным бронированием на дату того же фестиваля."""
    form = form_for(booking.festival, booking.venue)
    assert not form.is_valid()
    assert form.non_field_errors()


def test_form_rejects_occupied_venue_on_date_of_another_festival(booking, organizer):
    """Занятость определяется датой, а не фестивалем: другой фестиваль в тот же день."""
    same_day = Festival.objects.create(
        name="Тот же день",
        date=booking.festival.date,
        expected_attendees=10,
        organizer=organizer,
    )
    form = form_for(same_day, booking.venue)
    assert not form.is_valid()
    assert form.non_field_errors()


def test_form_accepts_other_venue_on_busy_date(booking, another_venue):
    assert form_for(booking.festival, another_venue).is_valid()


def test_form_accepts_venue_after_cancellation(cancelled_booking):
    """Отменённое бронирование площадку не занимает."""
    assert form_for(cancelled_booking.festival, cancelled_booking.venue).is_valid()


def test_form_accepts_venue_after_completion(completed_booking):
    """Завершённое бронирование площадку не занимает."""
    assert form_for(completed_booking.festival, completed_booking.venue).is_valid()


def test_form_accepts_current_booking_data_when_editing(booking):
    """При редактировании запись не конфликтует сама с собой (exclude(pk=self.pk))."""
    form = form_for(booking.festival, booking.venue, instance=booking)
    assert form.is_valid(), form.errors


def test_editing_into_venue_busy_with_another_booking_is_rejected(booking, another_booking):
    """Но чужая активная запись на той же площадке и дате по-прежнему блокирует."""
    form = form_for(booking.festival, another_booking.venue, instance=booking)
    assert not form.is_valid()
    assert form.non_field_errors()


def test_status_cannot_be_set_through_form(festival, venue):
    form = BookingForm(
        data={"festival": festival.pk, "venue": venue.pk, "status": "completed"},
    )
    assert form.is_valid()
    assert form.instance.status == "active"


def test_unknown_venue_is_rejected(festival, venue):
    form = BookingForm(data={"festival": festival.pk, "venue": venue.pk + 1000})
    assert not form.is_valid()
    assert "venue" in form.errors


def test_empty_form_reports_required_fields(db):
    form = BookingForm(data={})
    assert not form.is_valid()
    assert set(form.errors) == {"festival", "venue"}
