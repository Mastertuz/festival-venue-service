"""ПР14: пользовательская модель на основе AbstractUser и её админ-панель."""

import pytest
from django.conf import settings
from django.contrib import admin
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import AbstractUser
from django.db import IntegrityError, transaction

from conftest import TEST_PASSWORD
from users.admin import CustomUserAdmin
from users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "Fest-Test-2026"


def test_project_uses_custom_user_model():
    assert settings.AUTH_USER_MODEL == "users.User"
    assert get_user_model() is User
    assert issubclass(User, AbstractUser)


def test_name_field_and_required_fields():
    assert User._meta.get_field("name").max_length == 150
    assert User.REQUIRED_FIELDS == ["email", "name"]


def test_str_returns_name_and_falls_back_to_username():
    assert str(User(username="anna", name="Анна Петрова")) == "Анна Петрова"
    assert str(User(username="anna")) == "anna"


def test_create_user_stores_password_hash_and_authenticates():
    user = User.objects.create_user("anna", "anna@example.test", PASSWORD, name="Анна")
    assert user.password != PASSWORD
    assert user.password.startswith("pbkdf2_")
    assert authenticate(username="anna", password=PASSWORD) == user
    assert authenticate(username="anna", password="wrong") is None


def test_user_admin_is_based_on_django_user_admin():
    model_admin = admin.site._registry[User]
    assert type(model_admin) is CustomUserAdmin
    assert isinstance(model_admin, UserAdmin)
    assert model_admin.list_display == ("id", "username", "name", "email", "is_staff", "is_active")
    assert model_admin.search_fields == ("username", "name", "email")


def test_admin_forms_contain_name_field(admin_client):
    add_page = admin_client.get("/admin/users/user/add/").content.decode()
    assert 'name="name"' in add_page and 'name="email"' in add_page
    user = User.objects.create_user("anna", password=PASSWORD, name="Анна")
    change_page = admin_client.get(f"/admin/users/user/{user.pk}/change/").content.decode()
    assert "Дополнительная информация" in change_page
    assert 'name="groups"' in change_page and 'name="user_permissions"' in change_page


def test_admin_can_create_user_and_change_name(admin_client):
    response = admin_client.post(
        "/admin/users/user/add/",
        {
            "username": "boris",
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "name": "Борис",
            "email": "boris@example.test",
            # Служебные поля встроенной таблицы «Бронирования пользователя».
            "bookings-TOTAL_FORMS": "0",
            "bookings-INITIAL_FORMS": "0",
        },
    )
    assert response.status_code == 302
    user = User.objects.get(username="boris")
    assert user.name == "Борис" and user.check_password(PASSWORD)


# --- ПР15: пользователь из общей фикстуры user --------------------------------------


def test_user_fixture_creates_user_with_expected_data(user):
    assert user.pk is not None
    assert user.username == "test_user"
    assert user.email == "test_user@example.com"
    assert user.name == "Тестовый пользователь"


def test_password_is_stored_as_hash(user):
    """В базе лежит хеш, а не пароль; исходный пароль проходит проверку check_password()."""
    stored = User.objects.get(pk=user.pk).password
    assert stored != TEST_PASSWORD
    assert stored.startswith("pbkdf2_sha256$")
    assert user.check_password(TEST_PASSWORD)
    assert not user.check_password("wrong_password")


def test_two_users_with_same_password_get_different_hashes(user, another_user):
    """Каждый пароль хешируется со своей солью."""
    assert user.password != another_user.password


def test_str_prefers_name_to_username(user):
    assert str(user) == user.name


def test_username_must_be_unique(user):
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("test_user", "x@example.com", "pw", name="Дубль")


def test_new_user_has_no_privileges(user):
    assert user.is_active
    assert not user.is_staff and not user.is_superuser
    assert not user.has_perm("bookings.change_booking")


def test_create_superuser_sets_privilege_flags(db):
    admin_user = User.objects.create_superuser("root", "root@example.com", "pw", name="Админ")
    assert admin_user.is_staff and admin_user.is_superuser
    assert admin_user.has_perm("bookings.change_booking")
