from django.conf import settings
from django.contrib import admin
from django.urls import path

from config import settings as app_settings

urlpatterns = [path("admin/", admin.site.urls)] if app_settings.django_admin else []

if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    # The development server also serves static files and public media.
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
