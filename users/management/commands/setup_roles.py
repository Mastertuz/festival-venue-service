"""Команда управления: группа «Менеджеры бронирований» и её разрешения из кода (ПР14).

python manage.py setup_roles            # создать или дополнить группу
python manage.py setup_roles anna       # и включить в неё пользователя anna
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError

from bookings.models import Booking

GROUP_NAME = "Менеджеры бронирований"
# Два стандартных разрешения модели и одно собственное из Booking.Meta.permissions.
CODENAMES = ("view_booking", "change_booking", "cancel_booking")


class Command(BaseCommand):
    help = "Создать группу менеджеров бронирований, назначить ей права и добавить пользователей."

    def add_arguments(self, parser):
        parser.add_argument("usernames", nargs="*", help="Логины, которые нужно включить в группу")

    def handle(self, *args, **options):
        User = get_user_model()
        # Логины проверяются до изменений: при опечатке ничего не меняется.
        users = list(User.objects.filter(username__in=options["usernames"]))
        missing = set(options["usernames"]) - {user.username for user in users}
        if missing:
            raise CommandError("Нет пользователей: " + ", ".join(sorted(missing)))

        # Разрешение связано с моделью через ContentType.
        content_type = ContentType.objects.get_for_model(Booking)
        permissions = Permission.objects.filter(content_type=content_type, codename__in=CODENAMES)
        if len(permissions) != len(CODENAMES):
            raise CommandError("Разрешения не созданы: выполните python manage.py migrate.")

        group, created = Group.objects.get_or_create(name=GROUP_NAME)
        group.permissions.add(*permissions)
        for user in users:
            user.groups.add(group)

        action = "создана" if created else "уже существовала"
        self.stdout.write(self.style.SUCCESS(f"Группа «{GROUP_NAME}» {action}."))
        for permission in group.permissions.order_by("codename"):
            self.stdout.write(f"  bookings.{permission.codename} — {permission.name}")
        for user in users:
            self.stdout.write(f"  в группе: {user.username}")
