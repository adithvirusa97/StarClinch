import re

from django.core.exceptions import ValidationError
from django.db import models


class Channel(models.TextChoices):
    WHATSAPP = "whatsapp", "WhatsApp"
    EMAIL = "email", "Email"
    WEB_PUSH = "web_push", "Web Push"


class Trigger(models.Model):
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)

    def __str__(self):
        return self.name


VARIABLE_SOURCES = {"username", "email", "phone", "trigger_name"}


class NotificationTemplate(models.Model):
    trigger = models.ForeignKey(Trigger, on_delete=models.CASCADE, related_name="templates")
    channel = models.CharField(max_length=20, choices=Channel.choices)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    enabled = models.BooleanField(default=False)
    # Maps template placeholders (e.g. "name") to supported data sources.
    variable_mapping = models.JSONField(default=dict, blank=True)
    whatsapp_template_name = models.CharField(max_length=512, blank=True)
    whatsapp_language = models.CharField(max_length=20, default="en_US")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["trigger", "channel"], name="unique_trigger_channel"),
            models.CheckConstraint(condition=models.Q(channel__in=Channel.values), name="valid_notification_channel"),
        ]

    def clean(self):
        super().clean()
        mapping = self.variable_mapping
        if not isinstance(mapping, dict) or any(
            not isinstance(key, str)
            or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", key)
            or not isinstance(source, str)
            or source not in VARIABLE_SOURCES
            for key, source in mapping.items()
        ):
            raise ValidationError({"variable_mapping": "Map valid placeholder names to supported sources."})
        placeholders = set(re.findall(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}", self.subject + "\n" + self.body))
        if placeholders != set(mapping):
            raise ValidationError({"variable_mapping": "Provide exactly one mapping for each placeholder."})

    def __str__(self):
        return f"{self.trigger} / {self.get_channel_display()}"
