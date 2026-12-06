"""Общие фикстуры тестов. Django и тестовую базу настраивает pytest-django.

Файл состоит из двух частей.

* Фикстуры ПР15 (раздел «Общие фикстуры ПР15»): пользователи, организатор, площадка,
  фестиваль, бронирования трёх статусов и авторизованные клиенты. Каждая фикстура создаёт
  записи в тестовой базе данных заново для каждого теста, поэтому тесты не зависят друг от
  друга и от рабочей базы db.sqlite3.
* Более ранние вспомогательные средства (default_owner(), owner_client(), orm_data и др.):
  ими пользуются тесты ПР9–ПР14, они сохранены без изменений.
"""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

import db.database
from bookings.models import Booking
from festivals.models import Festival, Organizer
from venues.models import Venue


def default_owner():
    """Владелец тестовых бронирований по умолчанию (одна и та же запись в пределах теста)."""
    from django.contrib.auth import get_user_model

    owner, _ = get_user_model().objects.get_or_create(
        username="owner", defaults={"name": "Владелец", "email": "owner@example.test"}
    )
    return owner


def owner_client(**kwargs):
    """Тестовый клиент, вошедший под владельцем тестовых бронирований."""
    from django.test import Client

    client = Client(**kwargs)
    client.force_login(default_owner())
    return client


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Путь к временной базе SQLite: подменяет db.database.DB_PATH на время теста."""
    path = tmp_path / "test.sqlite"
    monkeypatch.setattr(db.database, "DB_PATH", path)
    return path


@pytest.fixture
def squash():
    """Вернуть функцию, сжимающую пробельные символы в HTML-ответе до одного пробела."""

    def _squash(response) -> str:
        return " ".join(response.content.decode().split())

    return _squash


@pytest.fixture
def orm_data(db):
    """Тестовые данные в базе Django: две площадки, фестиваль на сегодня и два бронирования.

    Бронирование 1 активно (площадка «Городской парк»), бронирование 2 отменено
    (площадка «Арена <b>»): отменённое бронирование площадку не блокирует.
    """
    organizer = Organizer.objects.create(name="АНО «Арт-Ивент»")
    park = Venue.objects.create(name="Городской парк", capacity=5000)
    arena = Venue.objects.create(name="Арена <b>", capacity=2000)
    festival = Festival.objects.create(
        name="Фестиваль уличной музыки",
        date=date.today(),
        expected_attendees=4500,
        organizer=organizer,
    )
    active = Booking.objects.create(user=default_owner(), festival=festival, venue=park)
    cancelled = Booking.objects.create(
        user=default_owner(), festival=festival, venue=arena, status=Booking.Status.CANCELLED
    )
    return {
        "organizer": organizer,
        "park": park,
        "arena": arena,
        "festival": festival,
        "active": active,
        "cancelled": cancelled,
    }


@pytest.fixture
def media_root(settings, tmp_path):
    """Временный каталог медиафайлов: загруженные в тестах изображения не попадают в media/."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


# --- Общие фикстуры ПР15 -----------------------------------------------------------------------
#
# Пароль тестовых пользователей. Он нужен только тестам входа; в рабочую базу не попадает.
TEST_PASSWORD = "test_password123"


@pytest.fixture
def user(db):
    """Первый тестовый пользователь (create_user() сохраняет пароль в виде хеша)."""
    return get_user_model().objects.create_user(
        username="test_user",
        email="test_user@example.com",
        password=TEST_PASSWORD,
        name="Тестовый пользователь",
    )


@pytest.fixture
def another_user(db):
    """Второй пользователь: нужен там, где проверяется доступ к чужим данным."""
    return get_user_model().objects.create_user(
        username="another_user",
        email="another_user@example.com",
        password=TEST_PASSWORD,
        name="Другой пользователь",
    )


@pytest.fixture
def organizer(db):
    """Организатор фестивалей."""
    return Organizer.objects.create(name="Тестовый организатор")


@pytest.fixture
def venue(db):
    """Тестовая площадка (в методических указаниях ей соответствует помещение Room)."""
    return Venue.objects.create(name="Тестовая площадка", capacity=500)


@pytest.fixture
def another_venue(db):
    """Вторая площадка: на неё оформляются бронирования другого пользователя."""
    return Venue.objects.create(name="Другая площадка", capacity=1500)


@pytest.fixture
def festival(db, organizer):
    """Фестиваль на завтрашнюю дату: так бронирование никогда не оказывается просроченным.

    Дата бронирования хранится у фестиваля, поэтому у фикстур бронирований нет отдельной даты.
    """
    return Festival.objects.create(
        name="Тестовый фестиваль",
        date=timezone.localdate() + timedelta(days=1),
        expected_attendees=300,
        organizer=organizer,
    )


@pytest.fixture
def booking(db, user, venue, festival):
    """Активное бронирование первого пользователя."""
    return Booking.objects.create(
        user=user, venue=venue, festival=festival, status=Booking.Status.ACTIVE
    )


@pytest.fixture
def cancelled_booking(db, user, venue, festival):
    """Отменённое бронирование: площадку на дату не блокирует."""
    return Booking.objects.create(
        user=user, venue=venue, festival=festival, status=Booking.Status.CANCELLED
    )


@pytest.fixture
def completed_booking(db, user, venue, festival):
    """Завершённое бронирование: площадку на дату не блокирует."""
    return Booking.objects.create(
        user=user, venue=venue, festival=festival, status=Booking.Status.COMPLETED
    )


@pytest.fixture
def another_booking(db, another_user, another_venue, festival):
    """Активное бронирование второго пользователя (другая площадка, та же дата)."""
    return Booking.objects.create(
        user=another_user,
        venue=another_venue,
        festival=festival,
        status=Booking.Status.ACTIVE,
    )


@pytest.fixture
def authenticated_client(client, user):
    """Клиент с выполненным входом первого пользователя (force_login() не проверяет пароль)."""
    client.force_login(user)
    return client


@pytest.fixture
def another_client(another_user):
    """Отдельный клиент второго пользователя: его сеанс не связан с клиентом client."""
    second_client = Client()
    second_client.force_login(another_user)
    return second_client
