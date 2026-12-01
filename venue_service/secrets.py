"""Получение секретного ключа Django без хранения его в репозитории (ПР14)."""

import os

from django.core.management.utils import get_random_secret_key

ENV_NAME = "DJANGO_SECRET_KEY"


def load_secret_key(path):
    """Ключ из переменной окружения DJANGO_SECRET_KEY или из локального файла path.

    Если файла нет (первый запуск на этом компьютере), создаётся новый случайный ключ.
    Файл доступен только владельцу и указан в .gitignore.
    """
    key = os.environ.get(ENV_NAME)
    if key:
        return key
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()
    key = get_random_secret_key()
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(key)
    return key
