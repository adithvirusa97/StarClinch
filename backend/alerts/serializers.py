from copy import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import NotificationTemplate, Trigger


class TriggerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trigger
        fields = ["id", "slug", "name"]

    def validate_slug(self, value):
        if self.instance and value != self.instance.slug:
            raise serializers.ValidationError("A trigger's slug cannot be changed.")
        return value


class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = [
            "id", "trigger", "channel", "subject", "body", "enabled",
            "variable_mapping", "whatsapp_template_name", "whatsapp_language",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate(self, attrs):
        candidate = copy(self.instance) if self.instance else NotificationTemplate()
        for field, value in attrs.items():
            setattr(candidate, field, value)
        try:
            candidate.full_clean(validate_unique=False, validate_constraints=False)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return attrs
