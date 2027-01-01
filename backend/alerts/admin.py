from django.contrib import admin

from .models import NotificationTemplate, Trigger

admin.site.register(Trigger)
admin.site.register(NotificationTemplate)
