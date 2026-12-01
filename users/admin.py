from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from bookings.models import Booking

from .models import User


class BookingInline(admin.TabularInline):
    """Бронирования пользователя в его карточке: статус можно изменить, состав — нет."""

    model = Booking
    fields = ("festival", "venue", "status")
    readonly_fields = ("festival", "venue")
    extra = 0
    can_delete = False
    show_change_link = True
    verbose_name = "бронирование"
    verbose_name_plural = "Бронирования пользователя"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("festival", "venue")

    def has_add_permission(self, request, obj=None):
        return False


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
    inlines = (BookingInline,)

    # fieldsets — разделы страницы изменения, add_fieldsets — страницы создания пользователя.
    fieldsets = UserAdmin.fieldsets + (("Дополнительная информация", {"fields": ("name",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Дополнительная информация", {"fields": ("name", "email")}),
    )
