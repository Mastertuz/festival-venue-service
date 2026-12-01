from django.contrib.auth import views as auth_views
from django.urls import path

from homepage.context_processors import SITE_NAME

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
]
