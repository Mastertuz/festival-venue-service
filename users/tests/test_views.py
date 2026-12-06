"""ПР15: представления пользователей — регистрация, вход, выход и профиль."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from conftest import TEST_PASSWORD

User = get_user_model()


def registration_post(**changes):
    data = {
        "username": "new_user",
        "name": "Новый пользователь",
        "email": "new_user@example.com",
        "password1": "StrongPassword123!",
        "password2": "StrongPassword123!",
    }
    return data | changes


# --- регистрация --------------------------------------------------------------------


def test_register_page_opens(client, db):
    response = client.get(reverse("users:register"))
    assert response.status_code == 200
    assert "registration/register.html" in [t.name for t in response.templates]


def test_register_creates_user_and_redirects_to_done_page(client, db):
    response = client.post(reverse("users:register"), registration_post())
    assert response.status_code == 302
    assert response.url == reverse("users:register_done")
    created = User.objects.get(username="new_user")
    assert created.check_password("StrongPassword123!")
    # Автоматического входа нет.
    assert "_auth_user_id" not in client.session


def test_register_with_invalid_data_creates_nothing(client, user):
    response = client.post(reverse("users:register"), registration_post(username=user.username))
    assert response.status_code == 200
    assert response.context["form"].errors
    assert User.objects.count() == 1


def test_register_done_page_links_to_login(client, db):
    response = client.get(reverse("users:register_done"))
    assert response.status_code == 200
    assert f'href="{reverse("users:login")}"' in response.content.decode()


# --- вход и выход -------------------------------------------------------------------


def test_login_page_opens(client, db):
    response = client.get(reverse("users:login"))
    assert response.status_code == 200
    assert "registration/login.html" in [t.name for t in response.templates]


def test_user_can_login(client, user):
    response = client.post(
        reverse("users:login"), {"username": user.username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 302
    assert response.url == reverse("homepage:index")
    assert response.wsgi_request.user.is_authenticated
    assert client.session["_auth_user_id"] == str(user.pk)


def test_user_cannot_login_with_wrong_password(client, user):
    response = client.post(
        reverse("users:login"), {"username": user.username, "password": "wrong_password"}
    )
    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated
    assert "Неверный логин или пароль" in response.content.decode()


def test_unknown_user_cannot_login(client, db):
    response = client.post(reverse("users:login"), {"username": "nobody", "password": "x"})
    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated


def test_login_redirects_to_next_page(client, user):
    response = client.post(
        reverse("users:login"),
        {"username": user.username, "password": TEST_PASSWORD, "next": reverse("bookings:list")},
    )
    assert response.url == reverse("bookings:list")


def test_user_can_logout(authenticated_client):
    response = authenticated_client.post(reverse("users:logout"))
    assert response.status_code == 302
    assert not response.wsgi_request.user.is_authenticated
    assert "_auth_user_id" not in authenticated_client.session


def test_logout_by_get_is_not_allowed(authenticated_client):
    """В Django 5 LogoutView завершает сеанс только по POST."""
    assert authenticated_client.get(reverse("users:logout")).status_code == 405
    assert "_auth_user_id" in authenticated_client.session


def test_after_logout_protected_page_requires_login_again(authenticated_client):
    authenticated_client.post(reverse("users:logout"))
    response = authenticated_client.get(reverse("bookings:list"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))


# --- профиль ------------------------------------------------------------------------


def test_profile_page_opens(authenticated_client):
    response = authenticated_client.get(reverse("users:profile"))
    assert response.status_code == 200
    assert "registration/profile.html" in [t.name for t in response.templates]


def test_profile_page_works_with_current_user(authenticated_client, user):
    response = authenticated_client.get(reverse("users:profile"))
    assert response.context["form"].instance == user
    html = response.content.decode()
    assert user.username in html and user.email in html


def test_user_can_update_profile(authenticated_client, user):
    response = authenticated_client.post(
        reverse("users:profile"), {"name": "Обновлённое имя", "email": "updated@example.com"}
    )
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.name == "Обновлённое имя"
    assert user.email == "updated@example.com"
    assert user.username == "test_user"


def test_profile_cannot_change_username_or_privileges(authenticated_client, user):
    authenticated_client.post(
        reverse("users:profile"),
        {
            "name": user.name,
            "email": user.email,
            "username": "hacker",
            "is_staff": "on",
            "is_superuser": "on",
        },
    )
    user.refresh_from_db()
    assert user.username == "test_user"
    assert not user.is_staff and not user.is_superuser


def test_profile_changes_only_current_users_data(authenticated_client, user, another_user):
    authenticated_client.post(
        reverse("users:profile"),
        {"name": "Новое имя", "email": user.email, "id": another_user.pk},
    )
    another_user.refresh_from_db()
    assert another_user.name == "Другой пользователь"


def test_invalid_profile_data_is_not_saved(authenticated_client, user, another_user):
    response = authenticated_client.post(
        reverse("users:profile"), {"name": "Имя", "email": another_user.email}
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.email == "test_user@example.com"


def test_anonymous_user_is_redirected_from_profile(client, db):
    response = client.get(reverse("users:profile"))
    assert response.status_code == 302
    assert response.url == f"{reverse('users:login')}?next={reverse('users:profile')}"


def test_anonymous_post_to_profile_changes_nothing(client, user):
    response = client.post(reverse("users:profile"), {"name": "X", "email": "x@example.com"})
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.name == "Тестовый пользователь"


def test_password_change_page_requires_login(client, db):
    response = client.get(reverse("users:password_change"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))
