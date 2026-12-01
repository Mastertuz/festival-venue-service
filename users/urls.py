from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from homepage.context_processors import SITE_NAME

from . import views
from .forms import LoginForm

app_name = "users"


def page_context(title):
    """Заголовок страницы для стандартных представлений Django.

    LoginView и некоторые другие встроенные представления сами кладут в контекст переменную
    site_name (это адрес сервера), поэтому название сервиса передаётся явно: extra_context
    имеет приоритет.
    """
    return {"title": title, "site_name": SITE_NAME}


urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=LoginForm,
            extra_context=page_context("Вход"),
        ),
        name="login",
    ),
    # LogoutView в Django 5 завершает сеанс только по POST-запросу.
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileUpdateView.as_view(), name="profile"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("register-done/", views.RegisterDoneView.as_view(), name="register_done"),
    # Смена пароля авторизованным пользователем: нужно знать текущий пароль.
    path(
        "password-change/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            success_url=reverse_lazy("users:password_change_done"),
            extra_context=page_context("Смена пароля"),
        ),
        name="password_change",
    ),
    path(
        "password-change/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html",
            extra_context=page_context("Пароль изменён"),
        ),
        name="password_change_done",
    ),
    # Восстановление забытого пароля: запрос письма, ссылка из письма, новый пароль.
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            email_template_name="registration/password_reset_email.html",
            subject_template_name="registration/password_reset_subject.txt",
            extra_email_context={"service_name": SITE_NAME},
            success_url=reverse_lazy("users:password_reset_done"),
            extra_context=page_context("Восстановление пароля"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html",
            extra_context=page_context("Письмо отправлено"),
        ),
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("users:password_reset_complete"),
            extra_context=page_context("Новый пароль"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html",
            extra_context=page_context("Пароль восстановлен"),
        ),
        name="password_reset_complete",
    ),
]
