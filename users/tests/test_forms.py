"""ПР15: формы пользовательской подсистемы — регистрация, профиль и вход."""

import pytest
from django.contrib.auth import get_user_model

from users.forms import CustomUserCreationForm, LoginForm, UserProfileForm

User = get_user_model()

PASSWORD = "StrongPassword123!"


def registration_data(**changes):
    data = {
        "username": "new_user",
        "email": "new_user@example.com",
        "name": "Новый пользователь",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    return data | changes


# --- регистрация --------------------------------------------------------------------


def test_registration_form_valid_data(db):
    form = CustomUserCreationForm(data=registration_data())
    assert form.is_valid(), form.errors


def test_registration_form_saves_user_with_hashed_password(db):
    form = CustomUserCreationForm(data=registration_data())
    assert form.is_valid()
    saved = form.save()
    saved.refresh_from_db()
    assert saved.name == "Новый пользователь"
    assert saved.password != PASSWORD
    assert saved.check_password(PASSWORD)
    assert not saved.is_staff and not saved.is_superuser


def test_registration_form_rejects_different_passwords(db):
    form = CustomUserCreationForm(data=registration_data(password2="AnotherPassword123!"))
    assert not form.is_valid()
    assert "password2" in form.errors


def test_registration_form_rejects_existing_username(user):
    form = CustomUserCreationForm(data=registration_data(username=user.username))
    assert not form.is_valid()
    assert "username" in form.errors


def test_registration_form_rejects_username_differing_only_in_case(user):
    form = CustomUserCreationForm(data=registration_data(username=user.username.upper()))
    assert not form.is_valid()
    assert "username" in form.errors


def test_registration_form_rejects_used_email_in_any_case(user):
    form = CustomUserCreationForm(data=registration_data(email=user.email.upper()))
    assert not form.is_valid()
    assert "email" in form.errors


def test_registration_form_rejects_password_equal_to_username(db):
    """Собственная проверка clean_password2(): регистр не учитывается."""
    form = CustomUserCreationForm(
        data=registration_data(
            username="Zx9kLm2Qp7", password1="zx9klm2qp7", password2="zx9klm2qp7"
        )
    )
    assert not form.is_valid()
    assert "Пароль не должен совпадать с логином." in form.errors["password2"]


@pytest.mark.parametrize("password", ["12345", "short1", "11111111", "password"])
def test_registration_form_rejects_weak_passwords(db, password):
    """Работают валидаторы AUTH_PASSWORD_VALIDATORS: длина, простота, только цифры."""
    form = CustomUserCreationForm(data=registration_data(password1=password, password2=password))
    assert not form.is_valid()
    assert "password2" in form.errors


@pytest.mark.parametrize("field", ["username", "name", "email", "password1", "password2"])
def test_registration_form_requires_every_field(db, field):
    form = CustomUserCreationForm(data=registration_data(**{field: ""}))
    assert not form.is_valid()
    assert field in form.errors


def test_registration_form_does_not_expose_privilege_fields():
    assert list(CustomUserCreationForm().fields) == [
        "username",
        "name",
        "email",
        "password1",
        "password2",
    ]


# --- профиль ------------------------------------------------------------------------


def test_profile_form_has_only_name_and_email():
    assert list(UserProfileForm().fields) == ["name", "email"]


def test_profile_form_updates_name_and_email_but_not_username(user):
    form = UserProfileForm(
        data={"name": "Новое имя", "email": "new@example.com", "username": "hacker"},
        instance=user,
    )
    assert form.is_valid(), form.errors
    form.save()
    user.refresh_from_db()
    assert (user.name, user.email, user.username) == ("Новое имя", "new@example.com", "test_user")


def test_profile_form_rejects_email_of_another_user(user, another_user):
    form = UserProfileForm(data={"name": user.name, "email": another_user.email}, instance=user)
    assert not form.is_valid()
    assert "email" in form.errors


def test_profile_form_accepts_own_email(user):
    form = UserProfileForm(data={"name": "Имя", "email": user.email}, instance=user)
    assert form.is_valid(), form.errors


# --- вход ---------------------------------------------------------------------------


def test_login_form_accepts_correct_credentials(user):
    form = LoginForm(data={"username": user.username, "password": "test_password123"})
    assert form.is_valid(), form.errors
    assert form.get_user() == user


def test_login_form_reports_wrong_password_with_own_message(user):
    form = LoginForm(data={"username": user.username, "password": "wrong"})
    assert not form.is_valid()
    assert "Неверный логин или пароль" in form.non_field_errors()[0]


def test_login_form_rejects_inactive_user(user):
    user.is_active = False
    user.save()
    form = LoginForm(data={"username": user.username, "password": "test_password123"})
    assert not form.is_valid()
