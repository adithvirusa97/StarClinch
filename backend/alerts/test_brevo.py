from unittest.mock import patch

from django.test import TestCase, override_settings

from .delivery import deliver
from .models import Channel, DeliveryAttempt, NotificationTemplate, Trigger


@override_settings(EMAIL_PROVIDER="brevo", BREVO_API_KEY="test-key", BREVO_FROM_EMAIL="sender@example.com")
class BrevoTests(TestCase):
    def setUp(self):
        self.template = NotificationTemplate.objects.create(
            trigger=Trigger.objects.get(slug="login"), channel=Channel.EMAIL,
            subject="Hello {{name}}", body="Welcome {{name}}",
            variable_mapping={"name": "username"},
        )

    def test_send_uses_brevo_payload(self):
        with patch("alerts.delivery.post_json", return_value={"messageId": "brevo-id"}) as post:
            attempt = deliver(self.template, {"email": "ada@example.com"}, {"username": "Ada"})
        url, headers, payload = post.call_args.args
        self.assertEqual(url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(headers["api-key"], "test-key")
        self.assertEqual(payload["to"], [{"email": "ada@example.com"}])
        self.assertEqual(payload["textContent"], "Welcome Ada")
        self.assertEqual(attempt.status, DeliveryAttempt.Status.ACCEPTED)

    @override_settings(BREVO_API_KEY="")
    def test_missing_key_is_logged(self):
        with patch("alerts.delivery.post_json") as post:
            attempt = deliver(self.template, {"email": "ada@example.com"}, {"username": "Ada"})
        post.assert_not_called()
        self.assertEqual(attempt.status, DeliveryAttempt.Status.FAILED)

    def test_missing_message_id_is_failure(self):
        with patch("alerts.delivery.post_json", return_value={}):
            attempt = deliver(self.template, {"email": "ada@example.com"}, {"username": "Ada"})
        self.assertEqual(attempt.status, DeliveryAttempt.Status.FAILED)
