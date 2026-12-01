from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
    """Форма входа, унаследованная от AuthenticationForm.

    Проверку логина и пароля, активности учётной записи и получение пользователя по-прежнему
    выполняет базовый класс; здесь изменены только подписи полей и текст ошибки входа.
    """

    error_messages = {
        # Остальные сообщения базового класса (например, inactive) сохраняются.
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверный логин или пароль. Проверьте введённые данные.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["password"].label = "Пароль"
