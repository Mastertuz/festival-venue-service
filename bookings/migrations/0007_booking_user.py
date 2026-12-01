"""ПР14: владелец бронирования (внешний ключ на пользовательскую модель).

SQLite не умеет добавлять обязательный внешний ключ «на месте»: Django пересоздаёт таблицу
bookings_booking, и триггеры ПР10, привязанные к ней, при этом теряются. Поэтому триггеры
явно удаляются до изменения таблицы и создаются заново после него. То же нужно делать в
каждой следующей миграции, которая пересоздаёт эту таблицу.
"""

from importlib import import_module

from django.conf import settings
from django.db import migrations, models

triggers = import_module("bookings.migrations.0006_active_booking_conflict_triggers")

# Служебная учётная запись для бронирований, созданных до появления пользователей.
LEGACY_USERNAME = "legacy_owner"


def assign_legacy_owner(apps, schema_editor):
    """Назначить владельца уже существующим бронированиям, если они есть."""
    Booking = apps.get_model("bookings", "Booking")
    orphans = Booking.objects.filter(user__isnull=True)
    if not orphans.exists():
        return
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    owner, _ = User.objects.get_or_create(
        username=LEGACY_USERNAME,
        # Неактивна и без пригодного пароля («!»): войти под ней нельзя.
        defaults={"name": "Архивный владелец", "is_active": False, "password": "!"},
    )
    orphans.update(user=owner)


def owner_field(**extra):
    return models.ForeignKey(
        on_delete=models.deletion.PROTECT,
        related_name="bookings",
        to=settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        **extra,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0006_active_booking_conflict_triggers"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunSQL(sql=triggers.REVERSE_SQL, reverse_sql=triggers.FORWARD_SQL),
        migrations.AddField(model_name="booking", name="user", field=owner_field(null=True)),
        migrations.RunPython(assign_legacy_owner, migrations.RunPython.noop),
        migrations.AlterField(model_name="booking", name="user", field=owner_field()),
        migrations.RunSQL(sql=triggers.FORWARD_SQL, reverse_sql=triggers.REVERSE_SQL),
    ]
