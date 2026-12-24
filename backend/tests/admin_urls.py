"""The URLs of a server with `DJANGO_ADMIN=true`."""

from django.contrib import admin
from django.urls import path

urlpatterns = [path("admin/", admin.site.urls)]
