"""ПР14: регистрация пользователей (UserCreationForm и CreateView)."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.views.generic import CreateView, TemplateView

from users.forms import CustomUserCreationForm
from users.views import RegisterDoneView, RegisterView

pytestmark = pytest.mark.django_db

URL = "/users/register/"
DONE = "/users/register-done/"
PASSWORD = "Fest-Test-2026"
User = get_user_model()


def form_data(**changes):
    data = {
        "username": "anna",
        "name": "Анна Петрова",
        "email": "anna@example.test",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    return data | changes


def squashed(response):
    return " ".join(response.content.decode().split())


def test_form_and_view_base_classes():
    assert issubclass(CustomUserCreationForm, UserCreationForm)
    assert CustomUserCreationForm.Meta.model is User
    assert issubclass(RegisterView, CreateView)
    assert issubclass(RegisterDoneView, TemplateView)
    assert list(CustomUserCreationForm().fields) == [
        "username",
        "name",
        "email",
        "password1",
        "password2",
    ]


def test_get_shows_form_with_password_help(client):
    html = squashed(client.get(URL))
    assert "<title>Регистрация – Festival Venue Service</title>" in html
    assert "csrfmiddlewaretoken" in html
    # Подсказки валидаторов пароля выводятся списком, а не экранированным HTML.
    assert "<ul><li>" in html.replace("</li> <li>", "</li><li>").replace("<ul> <li>", "<ul><li>")
    assert "&lt;ul&gt;" not in html


def test_valid_post_creates_user_and_shows_done_page(client):
    response = client.post(URL, form_data(), follow=True)
    assert response.redirect_chain == [(DONE, 302)]
    assert "Регистрация завершена" in squashed(response)
    assert 'href="/users/login/"' in squashed(response)
    user = User.objects.get(username="anna")
    assert user.name == "Анна Петрова" and user.email == "anna@example.test"
    assert user.password != PASSWORD and user.check_password(PASSWORD)
    assert not user.is_staff and not user.is_superuser
    assert not user.groups.exists() and not user.user_permissions.exists()
    # Автоматического входа нет: пользователь входит сам.
    assert "_auth_user_id" not in client.session


def test_privilege_fields_from_post_are_ignored(client):
    client.post(URL, form_data(is_staff="on", is_superuser="on"))
    user = User.objects.get(username="anna")
    assert not user.is_staff and not user.is_superuser


@pytest.mark.parametrize(
    ("changes", "field", "text"),
    [
        ({"username": "Boris"}, "username", "уже существует"),
        ({"email": "BORIS@example.test"}, "email", "уже используется"),
        ({"password2": PASSWORD + "x"}, "password2", "не совпадают"),
        ({"email": "not-an-email"}, "email", "правильный адрес"),
        ({"password1": "12345", "password2": "12345"}, "password2", "слишком"),
        (
            {"username": "Fest-Test-2026", "password1": PASSWORD, "password2": PASSWORD},
            "password2",
            "не должен совпадать с логином",
        ),
        ({"name": ""}, "name", "Обязательное поле"),
        ({"email": ""}, "email", "Обязательное поле"),
    ],
    ids=["login-taken", "email-taken", "mismatch", "bad-email", "weak", "as-login", "name", "mail"],
)
def test_invalid_data_is_rejected(client, changes, field, text):
    User.objects.create_user("boris", "boris@example.test", PASSWORD, name="Борис")
    response = client.post(URL, form_data(**changes))
    assert response.status_code == 200
    errors = " ".join(response.context["form"].errors.get(field, []))
    assert text in errors
    assert User.objects.count() == 1


def test_registered_user_can_log_in(client):
    client.post(URL, form_data())
    assert client.login(username="anna", password=PASSWORD)


def test_register_links(client):
    assert f'href="{URL}">Регистрация</a>' in squashed(client.get("/"))
    assert f'href="{URL}">Зарегистрироваться</a>' in squashed(client.get("/users/login/"))
