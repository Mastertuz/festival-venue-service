from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Админ-панель пользовательской модели на основе стандартного UserAdmin.

    UserAdmin даёт форму со сменой пароля, группами и разрешениями;
    """

    list_display = ("id", "username", "name", "email", "is_staff", "is_active")
    list_display_links = ("id", "username")
    search_fields = ("username", "name", "email")
    ordering = ("name", "username")
    list_per_page = 20

    # fieldsets — разделы страницы изменения, add_fieldsets — страницы создания пользователя.
    fieldsets = UserAdmin.fieldsets + (("Дополнительная информация", {"fields": ("name",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Дополнительная информация", {"fields": ("name", "email")}),
    )
