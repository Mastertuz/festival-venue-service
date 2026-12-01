from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Пользователь сервиса: стандартная учётная запись Django с именем для отображения.

    Поля username, password (хеш), email, группы, разрешения и признаки is_active, is_staff,
    is_superuser наследуются от AbstractUser.
    """

    # Имя, которое показывается в интерфейсе вместо логина.
    name = models.CharField(max_length=150, verbose_name="Имя")

    # Дополнительные поля, которые спрашивает команда createsuperuser (кроме username и пароля).
    REQUIRED_FIELDS = ["email", "name"]

    def __str__(self):
        return self.name or self.username

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
