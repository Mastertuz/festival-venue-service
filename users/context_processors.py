"""Собственный контекстный процессор пользовательской подсистемы (ПР14)."""


def navigation_context(request):
    """Переменные навигации, доступные во всех шаблонах.

    is_manager — у вошедшего пользователя есть право изменять любые бронирования (обычно оно
    получено через группу «Менеджеры бронирований»).
    """
    # У запроса, созданного без AuthenticationMiddleware, атрибута user нет.
    user = getattr(request, "user", None)
    return {
        "is_manager": bool(
            user and user.is_authenticated and user.has_perm("bookings.change_booking")
        ),
    }
