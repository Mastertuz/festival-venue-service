"""ПР14: смена пароля, восстановление пароля, письмо и токен."""

import re

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model, views
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.urls import resolve

pytestmark = pytest.mark.django_db

OLD = "Fest-Test-2026"
NEW = "Venue-Test-2027"
CHANGE = "/users/password-change/"
RESET = "/users/password-reset/"


@pytest.fixture
def anna():
    return get_user_model().objects.create_user("anna", "anna@example.test", OLD, name="Анна")


def squashed(response):
    return " ".join(response.content.decode().split())


def request_reset(client, email="anna@example.test"):
    return client.post(RESET, {"email": email})


def reset_path():
    """Путь ссылки восстановления из отправленного письма."""
    return re.search(r"http://testserver(\S+)", mail.outbox[-1].body).group(1)


@pytest.mark.parametrize(
    ("url", "view"),
    [
        (CHANGE, views.PasswordChangeView),
        (CHANGE + "done/", views.PasswordChangeDoneView),
        (RESET, views.PasswordResetView),
        (RESET + "done/", views.PasswordResetDoneView),
        (RESET + "MQ/token/", views.PasswordResetConfirmView),
        (RESET + "complete/", views.PasswordResetCompleteView),
    ],
)
def test_password_routes_use_django_views(url, view):
    assert resolve(url).func.view_class is view


def test_file_email_backend_is_configured_in_settings_module():
    from venue_service import settings as project

    assert project.EMAIL_BACKEND == "django.core.mail.backends.filebased.EmailBackend"
    assert project.EMAIL_FILE_PATH == settings.BASE_DIR / "sent_emails"
    assert project.DEFAULT_FROM_EMAIL == "noreply@festival-venue.example"


def test_password_change_requires_login(client):
    response = client.get(CHANGE)
    assert response.status_code == 302
    assert response.url == f"/users/login/?next={CHANGE}"


def test_password_change_with_correct_old_password(client, anna):
    client.force_login(anna)
    page = squashed(client.get(CHANGE))
    assert "<title>Смена пароля – Festival Venue Service</title>" in page
    response = client.post(
        CHANGE, {"old_password": OLD, "new_password1": NEW, "new_password2": NEW}
    )
    assert response.status_code == 302 and response.url == CHANGE + "done/"
    anna.refresh_from_db()
    assert anna.check_password(NEW) and not anna.check_password(OLD)
    # Текущий сеанс сохраняется после смены пароля.
    assert client.get(CHANGE + "done/").status_code == 200


@pytest.mark.parametrize(
    "data",
    [
        {"old_password": "wrong", "new_password1": NEW, "new_password2": NEW},
        {"old_password": OLD, "new_password1": NEW, "new_password2": NEW + "x"},
        {"old_password": OLD, "new_password1": "12345", "new_password2": "12345"},
    ],
    ids=["wrong-old", "mismatch", "weak"],
)
def test_password_change_rejects_invalid_data(client, anna, data):
    client.force_login(anna)
    response = client.post(CHANGE, data)
    assert response.status_code == 200 and response.context["form"].errors
    anna.refresh_from_db()
    assert anna.check_password(OLD)


def test_reset_sends_letter_with_link_made_from_template(client, anna):
    response = request_reset(client)
    assert response.status_code == 302 and response.url == RESET + "done/"
    assert len(mail.outbox) == 1
    letter = mail.outbox[0]
    assert letter.subject == "Восстановление пароля — Festival Venue Service"
    assert letter.from_email == "noreply@festival-venue.example"
    assert letter.to == ["anna@example.test"]
    assert "Здравствуйте, Анна!" in letter.body and "«anna»" in letter.body
    assert re.search(r"http://testserver/users/password-reset/[\w-]+/[\w-]+/", letter.body)


def test_letter_is_saved_to_files_by_file_backend(client, anna, settings, tmp_path):
    settings.EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    settings.EMAIL_FILE_PATH = tmp_path
    request_reset(client)
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    assert "To: anna@example.test" in files[0].read_text(encoding="utf-8")


def test_unknown_email_gets_same_answer_and_no_letter(client, anna):
    response = request_reset(client, "nobody@example.test")
    assert response.status_code == 302 and response.url == RESET + "done/"
    assert mail.outbox == []


def test_full_reset_scenario_and_token_stops_working_after_it(client, anna):
    request_reset(client)
    path = reset_path()
    # Первый переход проверяет токен и убирает его из адреса (перенаправление).
    first = client.get(path)
    assert first.status_code == 302 and first.url.endswith("/set-password/")
    assert "Сохранить новый пароль" in squashed(client.get(first.url))
    response = client.post(first.url, {"new_password1": NEW, "new_password2": NEW})
    assert response.status_code == 302 and response.url == RESET + "complete/"
    anna.refresh_from_db()
    assert anna.check_password(NEW)
    # Хеш пароля изменился, поэтому та же ссылка больше не действует.
    assert "недействительна" in squashed(client.get(path, follow=True))


def test_token_becomes_invalid_after_password_change_and_expires(anna, settings):
    token = default_token_generator.make_token(anna)
    assert default_token_generator.check_token(anna, token)
    settings.PASSWORD_RESET_TIMEOUT = -1
    assert not default_token_generator.check_token(anna, token)
    settings.PASSWORD_RESET_TIMEOUT = 259200
    anna.set_password(NEW)
    anna.save()
    assert not default_token_generator.check_token(anna, token)


def test_tampered_link_is_rejected(client, anna):
    request_reset(client)
    broken = reset_path().rstrip("/") + "x/"
    assert "недействительна" in squashed(client.get(broken, follow=True))


def test_links_to_password_pages(client, anna):
    assert f'href="{RESET}"' in squashed(client.get("/users/login/"))
    client.force_login(anna)
    assert f'href="{CHANGE}"' in squashed(client.get("/"))
