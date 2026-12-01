"""
URL configuration for venue_service project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings  # type: ignore[import-untyped]
from django.conf.urls.static import static  # type: ignore[import-untyped]
from django.contrib import admin  # type: ignore[import-untyped]
from django.urls import include, path  # type: ignore[import-untyped]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("homepage.urls")),
    path("venues/", include("venues.urls")),
    path("bookings/", include("bookings.urls")),
    path("users/", include("users.urls")),
]

# В режиме разработки загруженные файлы раздаёт сервер Django; в рабочей среде медиафайлы
# отдаёт веб-сервер или файловое хранилище.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if "debug_toolbar" in settings.INSTALLED_APPS:
    urlpatterns.append(path("__debug__/", include("debug_toolbar.urls")))

handler404 = "homepage.views.page_not_found"
