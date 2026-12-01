from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from bookings.models import Booking
from festivals.models import Festival, Organizer
from venue_service.search import search_text
from venue_service.utils import DataMixin
from venues.models import Venue

from .forms import BookingFilterForm, BookingForm

# Разрешения, дающие доступ к бронированиям других пользователей: полное имя разрешения —
# метка приложения и кодовое имя.
VIEW_ANY = "bookings.view_booking"
CHANGE_ANY = "bookings.change_booking"
CANCEL_ANY = "bookings.cancel_booking"

# Площадка считается «часто бронируемой», если у неё больше стольких активных бронирований.
POPULAR_THRESHOLD = 2

# Допустимые значения параметра sort и соответствующие им поля модели. Произвольное значение
# из URL в order_by() не передаётся: неизвестный параметр заменяется сортировкой по дате.
SORT_FIELDS = {
    "date": "festival__date",
    "venue": "venue__name",
    "festival": "festival__name",
    "organizer": "festival__organizer__name",
}
DEFAULT_SORT = "date"

# Часть сообщения триггеров базы данных (ПР10), по которой отличают конфликт бронирований.
CONFLICT_TEXT = "Площадка уже забронирована"

# Поля, по которым ищется текст из параметра q (в том числе поля связанных моделей).
SEARCH_FIELDS = ["festival__name", "venue__name", "festival__organizer__name"]


class BookingListView(LoginRequiredMixin, DataMixin, ListView):
    """Список бронирований: поиск, фильтры, сортировка и постраничный вывод.

    Параметры фильтрации проверяет форма BookingFilterForm. Пагинацию включает ListView:
    число записей на странице (paginate_by) берётся из примеси DataMixin, номер страницы
    ListView получает из GET-параметра page сам.
    """

    model = Booking
    template_name = "bookings/booking_list.html"
    context_object_name = "bookings"
    # Заголовок страницы формирует примесь, описание — статические данные из extra_context.
    title_page = "Бронирования"
    extra_context = {"page_description": "Просмотр, поиск и фильтрация бронирований"}
    # allow_empty = True: список без результатов открывается и показывает сообщение
    # «Бронирования не найдены». При False пустая выборка дала бы страницу 404.
    allow_empty = True

    def get_queryset(self):
        """Выборка бронирований с учётом проверенных параметров фильтрации и сортировки."""
        # Форма проверяет GET-параметры. Без параметров она не связана с данными
        # (is_bound == False), и страница открывается со всеми бронированиями.
        self.filter_form = BookingFilterForm(self.request.GET or None)
        self.filter_valid = self.filter_form.is_bound and self.filter_form.is_valid()

        # Значения по умолчанию: пока форма не прошла проверку, ей не доверяют и не фильтруют.
        self.only_active = False
        self.query = ""
        self.sort = DEFAULT_SORT
        self.descending = False
        selected_date = None
        selected_venue = None
        selected_organizer = None

        # cleaned_data доступен только после успешного is_valid(): значения уже преобразованы
        # (дата — в date, площадка и организатор — в объекты моделей).
        if self.filter_valid:
            data = self.filter_form.cleaned_data
            self.only_active = data["active"]
            selected_date = data["date"]
            selected_venue = data["venue"]
            selected_organizer = data["organizer"]
            self.query = data["q"]
            self.sort = data["sort"] or DEFAULT_SORT
            self.descending = data["dir"] == "desc"

        # Свои бронирования (все — только с разрешением на просмотр). Ограничение стоит первым:
        # параметры фильтрации ниже могут лишь сузить этот набор, но не расширить его.
        bookings_data = Booking.objects.available_to(self.request.user, VIEW_ANY)

        # Фильтр по статусу: только активные бронирования (метод пользовательского QuerySet).
        if self.only_active:
            bookings_data = bookings_data.active()

        # Фильтр по дате: условие по полю связанной модели (дата проведения фестиваля).
        if selected_date:
            bookings_data = bookings_data.filter(festival__date=selected_date)

        # Фильтр по площадке (по внешнему ключу) и по организатору (через фестиваль).
        if selected_venue:
            bookings_data = bookings_data.filter(venue=selected_venue)
        if selected_organizer:
            bookings_data = bookings_data.filter(festival__organizer=selected_organizer)

        # Поиск по нескольким полям: фестиваль, площадка, организатор.
        bookings_data = search_text(bookings_data, SEARCH_FIELDS, self.query)

        # Сортировка по выбранному полю из заранее заданного соответствия (форма уже отклонила
        # значения не из списка); при равенстве значений порядок определяет идентификатор.
        # Префикс «-» меняет направление.
        sort_fields = [SORT_FIELDS[self.sort], "pk"]
        if self.descending:
            sort_fields = [f"-{field}" for field in sort_fields]
        bookings_data = bookings_data.order_by(*sort_fields)

        # Поля связанных моделей через F(): названия берутся через внешние ключи без ручного
        # JOIN; values() возвращает словари с нужными ключами.
        return bookings_data.annotate(
            festival_name=F("festival__name"),
            booking_date=F("festival__date"),
            venue_name=F("venue__name"),
            capacity=F("venue__capacity"),
            organizer_name=F("festival__organizer__name"),
            owner_name=F("user__name"),
        ).values(
            "id",
            # Идентификатор владельца нужен шаблону, чтобы решить, какие кнопки показывать.
            "user_id",
            "owner_name",
            "festival_name",
            "booking_date",
            "venue_name",
            "capacity",
            "organizer_name",
            "status",
        )

    def get_context_data(self, **kwargs):
        """Дополняет контекст ListView формой фильтрации и динамическими значениями."""
        # Стандартный контекст ListView: bookings, page_obj, paginator, is_paginated.
        context = super().get_context_data(**kwargs)
        context["form"] = self.filter_form
        context["only_active"] = self.only_active
        context["query"] = self.query
        context["sort"] = self.sort
        context["descending"] = self.descending
        # Общее число записей с учётом фильтров (не только текущей страницы): его считает
        # пагинатор, поэтому лишнего запроса к базе данных не требуется.
        context["total_count"] = context["paginator"].count
        context["error"] = (
            "Проверьте введённые значения фильтров."
            if self.filter_form.is_bound and not self.filter_valid
            else None
        )
        return context


def save_booking_form(form):
    """Сохранить проверенную форму; вернуть True или добавить ошибку формы при конфликте.

    Booking.clean() уже проверил занятость площадки при is_valid(), но между проверкой и
    записью другой запрос мог занять ту же площадку на ту же дату. Тогда запись отклоняют
    триггеры базы данных (ПР10), а Django превращает отказ в IntegrityError. Пользователь
    получает ошибку формы, а не страницу 500.
    """
    try:
        # atomic() откатывает неудачную запись, не нарушая транзакцию запроса.
        with transaction.atomic():
            form.save()
    except IntegrityError as error:
        if CONFLICT_TEXT not in str(error):
            raise
        form.add_error(None, "Площадка уже забронирована на эту дату: есть активное бронирование.")
        return False
    return True


class BookingSaveMixin:
    """Сохранение формы бронирования для CreateView и UpdateView (общая часть).

    Занятость площадки уже проверена при is_valid() в Booking.clean(). Здесь запись защищена
    от конкурентных запросов: конфликт, который отклонил триггер базы данных, становится
    ошибкой формы, а не страницей 500. Сообщение об успехе задаёт success_message класса.
    """

    success_url = reverse_lazy("bookings:list")
    success_message = ""

    def form_valid(self, form):
        if not save_booking_form(form):
            # Форма с добавленной общей ошибкой показывается повторно, объект не сохранён.
            return self.form_invalid(form)
        self.object = form.instance
        messages.success(self.request, self.success_message)
        # После успешного POST выполняется перенаправление (Post/Redirect/Get).
        return redirect(self.get_success_url())


class BookingCreateView(LoginRequiredMixin, DataMixin, BookingSaveMixin, CreateView):
    """Создание бронирования: GET показывает пустую форму, POST проверяет и сохраняет."""

    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"
    title_page = "Создание бронирования"
    success_message = "Бронирование создано."

    def get_initial(self):
        """Начальное значение формы: ближайший фестиваль, который ещё не прошёл."""
        initial = super().get_initial()
        initial["festival"] = Festival.objects.filter(date__gte=timezone.localdate()).first()
        return initial

    def form_valid(self, form):
        # Владельца назначает сервер: поля user в форме нет, значение из запроса не читается.
        form.instance.user = self.request.user
        return super().form_valid(form)


class BookingUpdateView(LoginRequiredMixin, DataMixin, BookingSaveMixin, UpdateView):
    """Редактирование бронирования: форма связывается с существующим объектом (instance)."""

    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"
    context_object_name = "booking"
    # Параметр маршрута называется booking_id, а не pk (стандартное имя).
    pk_url_kwarg = "booking_id"
    title_page = "Редактирование бронирования"
    success_message = "Изменения сохранены."

    def get_queryset(self):
        """Свои активные бронирования (любые — с разрешением change_booking), иначе 404."""
        return Booking.objects.active().available_to(self.request.user, CHANGE_ANY)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Текущую запись исключает из проверки занятости Booking.clean() (exclude(pk=self.pk)).
        return self.get_mixin_context(
            context, title=f"Редактирование бронирования №{self.object.pk}"
        )


# login_required стоит первым (внешним): анонимный пользователь уходит на страницу входа ещё
# до проверки метода запроса.
@login_required
@require_POST
def booking_cancel(request, booking_id):
    """Отмена бронирования: меняет статус, запись остаётся в базе данных.

    Операция изменяет данные, поэтому доступна только методом POST (GET даёт ответ 405)
    и защищена CSRF-токеном формы.
    """
    # Отменить можно своё активное бронирование (любое — с разрешением cancel_booking).
    # Чужое, отсутствующее и уже отменённое дают один и тот же ответ 404: по ответу нельзя
    # узнать, существует ли чужая запись.
    bookings = Booking.objects.active().available_to(request.user, CANCEL_ANY)
    booking = get_object_or_404(bookings, pk=booking_id)
    booking.cancel()
    messages.success(request, f"Бронирование №{booking.pk} отменено.")
    return redirect("bookings:list")


class BookingDetailView(LoginRequiredMixin, DataMixin, DetailView):
    """Карточка бронирования: объект выбирается по первичному ключу из адреса."""

    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"
    # Параметр маршрута называется booking_id, а не pk (стандартное имя).
    pk_url_kwarg = "booking_id"
    title_page = "Бронирование"

    def get_queryset(self):
        """Доступное пользователю бронирование и связанные с ним объекты одним запросом."""
        return Booking.objects.available_to(self.request.user, VIEW_ANY).select_related(
            "festival__organizer", "venue", "user"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Заголовок страницы с номером бронирования (динамическое значение).
        return self.get_mixin_context(context, title=f"Бронирование №{self.object.pk}")


def statistics(request):
    # Количество бронирований по статусам одним запросом: Count() с условием Q(status=...).
    status_counts = Booking.objects.aggregate(
        total_bookings=Count("id"),
        active_bookings=Count("id", filter=Q(status=Booking.Status.ACTIVE)),
        cancelled_bookings=Count("id", filter=Q(status=Booking.Status.CANCELLED)),
        completed_bookings=Count("id", filter=Q(status=Booking.Status.COMPLETED)),
    )
    # Сводные показатели вместимости площадок.
    summary = Venue.objects.aggregate(
        venues_count=Count("id"),
        min_capacity=Min("capacity"),
        max_capacity=Max("capacity"),
        avg_capacity=Avg("capacity"),
        total_capacity=Sum("capacity"),
    )

    # Активные бронирования по площадкам. Запрос строится от модели Venue, поэтому площадки без
    # бронирований тоже попадают в результат (аналог LEFT JOIN); условие по статусу
    # применяется внутри Count(), а не к исходному набору площадок.
    venues_with_counts = Venue.objects.annotate(
        bookings_count=Count("bookings", filter=Q(bookings__status=Booking.Status.ACTIVE)),
    )
    by_venue = (
        venues_with_counts.annotate(venue_name=F("name"))
        .values("venue_name", "bookings_count")
        .order_by("-bookings_count", "venue_name")
    )

    # Фестивали и ожидаемые посетители по организаторам (группировка annotate + Count/Sum);
    # организаторы без фестивалей в статистику не попадают.
    by_organizer = (
        Organizer.objects.annotate(
            festivals_count=Count("festivals"),
            total_attendees=Sum("festivals__expected_attendees"),
            organizer_name=F("name"),
        )
        .filter(festivals_count__gt=0)
        .values("organizer_name", "festivals_count", "total_attendees")
        .order_by("-total_attendees")
    )

    # Условие по агрегату после группировки (в SQL это HAVING).
    popular = (
        venues_with_counts.filter(bookings_count__gt=POPULAR_THRESHOLD)
        .annotate(venue_name=F("name"))
        .values("venue_name", "bookings_count")
        .order_by("-bookings_count", "venue_name")
    )

    context = {
        "active_bookings_count": status_counts["active_bookings"],
        "status_counts": status_counts,
        "summary": summary,
        "by_venue": by_venue,
        "by_organizer": by_organizer,
        "popular": popular,
        "popular_threshold": POPULAR_THRESHOLD,
    }

    return render(
        request,
        "bookings/statistics.html",
        context,
    )
