"""Представления пользовательской подсистемы: регистрация (ПР14)."""

from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView

from venue_service.utils import DataMixin

from .forms import CustomUserCreationForm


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
