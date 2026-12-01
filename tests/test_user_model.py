"""ПР14: пользовательская модель на основе AbstractUser и её админ-панель."""

import pytest
from django.conf import settings
from django.contrib import admin
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import AbstractUser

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
