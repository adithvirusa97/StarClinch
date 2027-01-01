from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from .delivery import DeliveryError, deliver, render
from .models import Channel, DeliveryAttempt, NotificationTemplate, Trigger


@override_settings(
    POSTMARKAPP_TOKEN="test-token", POSTMARK_FROM_EMAIL="sender@example.com",
    WHATSAPP_ACCESS_TOKEN="test-token", PHONE_NUMBER_ID="123",
    ONESIGNAL_APP_ID="app", ONESIGNAL_REST_API_KEY="test-key",
)
class DeliveryTests(TestCase):
    def setUp(self):
        self.trigger = Trigger.objects.get(slug="login")
        self.values = {"username": "Ada", "email": "ada@example.com"}

    def template(self, channel):
        return NotificationTemplate.objects.create(
            trigger=self.trigger, channel=channel, subject="Hi {{name}}",
            body="Welcome {{name}} ({{address}}), {{name}}",
            variable_mapping={"name": "username", "address": "email"},
            whatsapp_template_name="login_v1", whatsapp_status="APPROVED",
        )

    def test_email_payload_and_audit(self):
        template = self.template(Channel.EMAIL)
        with patch("alerts.delivery.post_json", return_value={"MessageID": "email-id"}) as post:
            attempt = deliver(template, {"email": "ada@example.com"}, self.values)
        self.assertEqual(attempt.status, DeliveryAttempt.Status.ACCEPTED)
        self.assertEqual(attempt.provider_message_id, "email-id")
        self.assertEqual(post.call_args.args[2]["TextBody"], "Welcome Ada (ada@example.com), Ada")

    def test_whatsapp_parameters_follow_body_order(self):
        template = self.template(Channel.WHATSAPP)
        with patch("alerts.delivery.post_json", return_value={"messages": [{"id": "wamid"}]}) as post:
            attempt = deliver(template, {"phone": "+15551234567"}, self.values)
        payload = post.call_args.args[2]
        self.assertEqual(payload["to"], "15551234567")
        self.assertEqual(payload["template"]["components"][0]["parameters"], [
            {"type": "text", "text": "Ada"}, {"type": "text", "text": "ada@example.com"},
        ])
        self.assertEqual(attempt.status, DeliveryAttempt.Status.ACCEPTED)

    def test_push_targets_only_subscription(self):
        template = self.template(Channel.WEB_PUSH)
        with patch("alerts.delivery.post_json", return_value={"id": "push-id"}) as post:
            attempt = deliver(template, {"push_subscription_id": "subscription"}, self.values)
        self.assertEqual(post.call_args.args[2]["include_subscription_ids"], ["subscription"])
        self.assertTrue(post.call_args.args[2]["isAnyWeb"])
        self.assertEqual(attempt.status, DeliveryAttempt.Status.ACCEPTED)

    def test_missing_variables_and_provider_errors_are_recorded(self):
        template = self.template(Channel.EMAIL)
        with self.assertRaises(DeliveryError):
            render(template, {})
        attempt = deliver(template, {"email": "ada@example.com"}, {})
        self.assertEqual(attempt.status, DeliveryAttempt.Status.FAILED)
        with patch("alerts.delivery.post_json", side_effect=DeliveryError("Provider returned HTTP 401.")):
            attempt = deliver(template, {"email": "ada@example.com"}, self.values)
        self.assertEqual(attempt.error, "Provider returned HTTP 401.")

    @override_settings(POSTMARKAPP_TOKEN="")
    def test_missing_configuration_fails_without_network(self):
        template = self.template(Channel.EMAIL)
        with patch("alerts.delivery.post_json") as post:
            attempt = deliver(template, {"email": "ada@example.com"}, self.values)
        post.assert_not_called()
        self.assertEqual(attempt.status, DeliveryAttempt.Status.FAILED)


class TestSendAPITests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="admin", is_staff=True)
        self.template = NotificationTemplate.objects.create(
            trigger=Trigger.objects.get(slug="login"), channel=Channel.EMAIL,
            subject="Hello", body="Welcome",
        )
        self.url = f"/api/templates/{self.template.pk}/test-send/"

    def test_staff_only_and_recipient_validation(self):
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 401)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 400)

    @override_settings(POSTMARKAPP_TOKEN="token", POSTMARK_FROM_EMAIL="sender@example.com")
    def test_test_send_works_for_disabled_template(self):
        self.client.force_authenticate(user=self.admin)
        with patch("alerts.delivery.post_json", return_value={"MessageID": "email-id"}):
            response = self.client.post(self.url, {"email": "ada@example.com"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "accepted")

    @override_settings(ONESIGNAL_APP_ID="app", ONESIGNAL_REST_API_KEY="key")
    def test_push_test_uses_signed_in_admins_linked_subscription(self):
        from .models import NotificationProfile

        subscription = "123e4567-e89b-12d3-a456-426614174000"
        NotificationProfile.objects.create(user=self.admin, push_subscription_id=subscription)
        self.template.channel = Channel.WEB_PUSH
        self.template.save(update_fields=["channel"])
        self.client.force_authenticate(user=self.admin)
        with patch("alerts.delivery.post_json", return_value={"id": "push-id"}) as post:
            response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(post.call_args.args[2]["include_subscription_ids"], [subscription])
