"""Представления пользовательской подсистемы: регистрация и профиль (ПР14)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from venue_service.utils import DataMixin

from .forms import CustomUserCreationForm, UserProfileForm


class RegisterView(DataMixin, CreateView):
    """Регистрация: GET показывает форму, POST проверяет данные и создаёт пользователя."""

    form_class = CustomUserCreationForm
    template_name = "registration/register.html"
    success_url = reverse_lazy("users:register_done")
    title_page = "Регистрация"


class RegisterDoneView(DataMixin, TemplateView):
    """Страница успешной регистрации."""

    template_name = "registration/register_done.html"
    title_page = "Регистрация завершена"


class ProfileUpdateView(LoginRequiredMixin, DataMixin, SuccessMessageMixin, UpdateView):
    """Просмотр и редактирование собственного профиля.

    LoginRequiredMixin стоит первым: проверка входа выполняется раньше обработки запроса.
    Идентификатора пользователя в адресе нет, поэтому открыть чужой профиль невозможно.
    """

    form_class = UserProfileForm
    template_name = "registration/profile.html"
    success_url = reverse_lazy("users:profile")
    success_message = "Профиль сохранён."
    title_page = "Мой профиль"
    # Не «user»: так не перекрывается переменная request.user из контекстного процессора.
    context_object_name = "profile"

    def get_object(self, queryset=None):
        """Учётная запись текущего пользователя.

        Объект читается из базы заново: ModelForm изменяет его уже при проверке, и при ошибке
        в форме несохранённые значения не должны попасть в request.user (имя в навигации).
        """
        return get_user_model().objects.get(pk=self.request.user.pk)
