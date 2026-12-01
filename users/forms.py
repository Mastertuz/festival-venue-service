from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

User = get_user_model()

EMAIL_TAKEN = "Этот адрес электронной почты уже используется."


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


class UniqueEmailMixin:
    """Собственная проверка почты: адрес не должен принадлежать другой учётной записи.

    На уникальный адрес опирается восстановление пароля, а в модели AbstractUser поле email
    уникальным не является.
    """

    def clean_email(self):
        email = self.cleaned_data["email"]
        # self.instance.pk равен None при регистрации; в профиле своя запись исключается.
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(EMAIL_TAKEN)
        return email


class CustomUserCreationForm(UniqueEmailMixin, UserCreationForm):
    """Форма регистрации на основе UserCreationForm для пользовательской модели.

    Поля password1 и password2, их совпадение, валидаторы паролей, проверку уникальности
    логина и сохранение пароля в виде хеша даёт базовый класс.
    """

    email = forms.EmailField(
        label="Электронная почта", help_text="Нужна для восстановления пароля."
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "name", "email")
        labels = {"username": "Логин", "name": "Имя для отображения"}

    def clean_password2(self):
        """Собственное правило: пароль не должен совпадать с логином.

        В Django 5.2 у UserCreationForm нет метода clean_password2() (совпадение паролей
        проверяется в clean()), поэтому super().clean_password2() не вызывается.
        """
        password = self.cleaned_data.get("password2")
        username = self.cleaned_data.get("username")
        if username and password and password.casefold() == username.casefold():
            raise forms.ValidationError("Пароль не должен совпадать с логином.")
        return password


class UserProfileForm(UniqueEmailMixin, forms.ModelForm):
    """Форма профиля: изменяются только имя и почта.

    Поля перечислены явно: логина, пароля, групп и признаков is_staff/is_superuser в форме нет,
    поэтому значения с такими именами из запроса игнорируются.
    """

    email = forms.EmailField(label="Электронная почта")

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {"name": "Имя для отображения"}
