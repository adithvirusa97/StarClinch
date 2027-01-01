from copy import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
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
            "whatsapp_status", "updated_at",
        ]
        read_only_fields = ["updated_at", "whatsapp_template_name", "whatsapp_status"]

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

    def update(self, instance, validated_data):
        content_fields = ("body", "variable_mapping", "whatsapp_language", "channel")
        changed = any(
            field in validated_data and validated_data[field] != getattr(instance, field)
            for field in content_fields
        )
        if changed:
            validated_data["whatsapp_template_name"] = ""
            validated_data["whatsapp_status"] = "DRAFT"
        return super().update(instance, validated_data)


class TestSendSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(required=False)
    phone = serializers.RegexField(regex=r"^\+[1-9]\d{7,14}$", required=False)
    push_subscription_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        channel = self.context["template"].channel
        required = {"email": "email", "whatsapp": "phone", "web_push": "push_subscription_id"}[channel]
        if channel == "web_push" and required not in attrs and self.context.get("user"):
            from .models import NotificationProfile

            profile = NotificationProfile.objects.filter(user=self.context["user"]).first()
            if profile and profile.push_subscription_id:
                attrs[required] = profile.push_subscription_id
        if required not in attrs:
            raise serializers.ValidationError({required: "This field is required for this channel."})
        if "push_subscription_id" in attrs:
            attrs["push_subscription_id"] = str(attrs["push_subscription_id"])
        return attrs


class NotificationProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", required=False, allow_blank=True)
    phone = serializers.RegexField(
        regex=r"^\+[1-9]\d{7,14}$", required=False, allow_blank=True
    )

    class Meta:
        from .models import NotificationProfile
        model = NotificationProfile
        fields = ["email", "phone", "push_subscription_id"]

    def validate_email(self, value):
        from django.contrib.auth import get_user_model

        if value and get_user_model().objects.filter(email__iexact=value).exclude(
            pk=self.instance.user_id
        ).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    @transaction.atomic
    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if "email" in user_data:
            instance.user.email = user_data["email"]
            instance.user.save(update_fields=["email"])
        return super().update(instance, validated_data)


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        from django.contrib.auth import get_user_model
        model = get_user_model()
        fields = ["username", "email", "password"]
        extra_kwargs = {"email": {"required": True}}

    def validate_email(self, value):
        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.password_validation import validate_password

        user = get_user_model()(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        from django.contrib.auth import get_user_model

        return get_user_model().objects.create_user(**validated_data)
