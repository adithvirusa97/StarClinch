from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Channel, DeliveryAttempt, NotificationProfile, NotificationTemplate, Trigger


@override_settings(
    WHATSAPP_ACCESS_TOKEN="test", PHONE_NUMBER_ID="123",
    POSTMARKAPP_TOKEN="test", POSTMARK_FROM_EMAIL="sender@example.com",
    ONESIGNAL_APP_ID="test", ONESIGNAL_REST_API_KEY="test",
)
class AssessmentWorkflowTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="admin", is_staff=True)
        self.member = get_user_model().objects.create_user(
            username="ada", email="ada@example.com", password="strong-password-123"
        )
        self.subscription = "123e4567-e89b-12d3-a456-426614174000"
        NotificationProfile.objects.create(
            user=self.member, phone="+15551234567", push_subscription_id=self.subscription
        )

    @staticmethod
    def provider_response(url, headers, payload):
        if "graph.facebook.com" in url:
            return {"messages": [{"id": "wamid.test"}]}
        if "postmarkapp.com" in url:
            return {"MessageID": "email.test"}
        if "onesignal.com" in url:
            return {"id": "push.test"}
        raise AssertionError(f"Unexpected provider: {url}")

    def test_two_triggers_deliver_on_all_enabled_channels(self):
        for slug in ("login", "logout"):
            trigger = Trigger.objects.get(slug=slug)
            for channel in Channel.values:
                NotificationTemplate.objects.create(
                    trigger=trigger, channel=channel, enabled=True,
                    body=f"{slug} message for {{{{name}}}}",
                    variable_mapping={"name": "username"},
                    whatsapp_template_name=f"{slug}_v1" if channel == Channel.WHATSAPP else "",
                    whatsapp_status="APPROVED" if channel == Channel.WHATSAPP else "DRAFT",
                )
        with patch("alerts.delivery.post_json", side_effect=self.provider_response) as provider:
            response = self.client.post("/api/auth/login/", {
                "username": "ada", "password": "strong-password-123",
            }, format="json")
            self.assertEqual(response.status_code, 200)
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
            self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(provider.call_count, 6)
        self.assertEqual(DeliveryAttempt.objects.filter(status="accepted").count(), 6)
        payloads = [call.args[2] for call in provider.call_args_list]
        self.assertTrue(any(p.get("To") == "ada@example.com" for p in payloads))
        self.assertTrue(any(p.get("to") == "15551234567" for p in payloads))
        self.assertTrue(any(p.get("include_subscription_ids") == [self.subscription] for p in payloads))
        self.assertTrue(any(p.get("TextBody") == "logout message for ada" for p in payloads))

    def test_admin_edits_toggles_and_tests_template(self):
        self.client.force_authenticate(user=self.admin)
        trigger = Trigger.objects.get(slug="login")
        response = self.client.post("/api/templates/", {
            "trigger": trigger.pk, "channel": "email", "subject": "Welcome",
            "body": "Hello {{name}}", "variable_mapping": {"name": "username"},
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        url = f"/api/templates/{response.data['id']}/"
        response = self.client.patch(url, {"body": "Hi {{name}}", "enabled": True}, format="json")
        self.assertEqual(response.status_code, 200)
        with patch("alerts.delivery.post_json", side_effect=self.provider_response) as provider:
            response = self.client.post(url + "test-send/", {
                "email": "ada@example.com", "username": "ada",
            }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.call_args.args[2]["TextBody"], "Hi ada")
        response = self.client.patch(url, {"enabled": False}, format="json")
        self.assertFalse(response.data["enabled"])
