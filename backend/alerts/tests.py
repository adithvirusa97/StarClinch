from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Channel, NotificationTemplate, Trigger


class NotificationModelTests(TestCase):
    def setUp(self):
        self.trigger = Trigger.objects.get(slug="login")

    def test_default_triggers_are_seeded(self):
        self.assertTrue(Trigger.objects.filter(slug="logout").exists())

    def test_one_template_per_trigger_and_channel(self):
        NotificationTemplate.objects.create(
            trigger=self.trigger, channel=Channel.EMAIL, body="Welcome"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            NotificationTemplate.objects.create(
                trigger=self.trigger, channel=Channel.EMAIL, body="Another"
            )

    def test_mapping_must_match_placeholders(self):
        template = NotificationTemplate(
            trigger=self.trigger,
            channel=Channel.EMAIL,
            subject="Hello {{name}}",
            body="Welcome",
            variable_mapping={"name": "username"},
        )
        template.full_clean()
        template.variable_mapping = {}
        with self.assertRaises(ValidationError):
            template.full_clean()

    def test_mapping_rejects_unknown_sources(self):
        template = NotificationTemplate(
            trigger=self.trigger,
            channel=Channel.WEB_PUSH,
            body="Hello {{name}}",
            variable_mapping={"name": "password"},
        )
        with self.assertRaises(ValidationError):
            template.full_clean()
