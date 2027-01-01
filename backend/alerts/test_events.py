from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .delivery import DeliveryError
from .models import Channel, DeliveryAttempt, NotificationTemplate, Trigger


class WebsiteEventTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="ada", email="ada@example.com", password="strong-password-123"
        )
        self.login = Trigger.objects.get(slug="login")
        self.logout = Trigger.objects.get(slug="logout")

    def make_template(self, trigger, channel, enabled=True):
        return NotificationTemplate.objects.create(
            trigger=trigger, channel=channel, subject="Notice",
            body="Hello {{name}}", variable_mapping={"name": "username"}, enabled=enabled,
        )

    def test_login_and_logout_fire_only_enabled_templates(self):
        login_template = self.make_template(self.login, Channel.EMAIL)
        self.make_template(self.login, Channel.WEB_PUSH, enabled=False)
        logout_template = self.make_template(self.logout, Channel.EMAIL)
        with patch("alerts.events.deliver") as deliver:
            response = self.client.post("/api/auth/login/", {
                "username": "ada", "password": "strong-password-123",
            }, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(deliver.call_count, 1)
            self.assertEqual(deliver.call_args.args[0], login_template)
            self.assertEqual(deliver.call_args.args[2]["username"], "ada")
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
            self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
            self.assertEqual(deliver.call_count, 2)
            self.assertEqual(deliver.call_args.args[0], logout_template)

    def test_provider_failure_does_not_block_login(self):
        self.make_template(self.login, Channel.EMAIL)
        with patch.dict("alerts.delivery.SENDERS", {Channel.EMAIL: lambda *args: self.fail_send()}):
            response = self.client.post("/api/auth/login/", {
                "username": "ada", "password": "strong-password-123",
            }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(DeliveryAttempt.objects.get().status, DeliveryAttempt.Status.FAILED)

    @staticmethod
    def fail_send():
        raise DeliveryError("Unavailable.")

    def test_profile_is_self_service_and_validated(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch("/api/auth/profile/", {"phone": "+15551234567"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["phone"], "+15551234567")
        self.assertEqual(self.client.patch("/api/auth/profile/", {"phone": "invalid"}, format="json").status_code, 400)

    def test_registration_creates_nonstaff_user(self):
        response = self.client.post("/api/auth/register/", {
            "username": "grace", "email": "grace@example.com", "password": "strong-password-456",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(get_user_model().objects.get(username="grace").is_staff)

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        response = self.client.post("/api/auth/register/", {
            "username": "another", "email": "ADA@Example.com", "password": "strong-password-456",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertFalse(get_user_model().objects.filter(username="another").exists())

    def test_profile_rejects_another_users_email(self):
        other = get_user_model().objects.create_user(username="other", email="other@example.com")
        self.client.force_authenticate(user=other)
        response = self.client.patch("/api/auth/profile/", {"email": "ADA@example.com"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        other.refresh_from_db()
        self.assertEqual(other.email, "other@example.com")
        self.assertEqual(self.client.patch("/api/auth/profile/", {
            "email": "other@example.com",
        }, format="json").status_code, 200)

    def test_profile_updates_email_and_rejects_duplicate_subscription(self):
        subscription = "123e4567-e89b-12d3-a456-426614174000"
        self.client.force_authenticate(user=self.user)
        response = self.client.patch("/api/auth/profile/", {
            "email": "new@example.com", "push_subscription_id": subscription,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")

        other = get_user_model().objects.create_user(username="other")
        self.client.force_authenticate(user=other)
        response = self.client.patch("/api/auth/profile/", {
            "push_subscription_id": subscription,
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_profile_can_unlink_browser(self):
        self.client.force_authenticate(user=self.user)
        self.client.patch("/api/auth/profile/", {
            "push_subscription_id": "123e4567-e89b-12d3-a456-426614174000",
        }, format="json")
        response = self.client.patch("/api/auth/profile/", {"push_subscription_id": None}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["push_subscription_id"])
