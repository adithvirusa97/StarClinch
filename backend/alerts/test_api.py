from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Channel, DeliveryAttempt, NotificationTemplate, Trigger


class AdminAPITests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username="admin", password="test-password-123", is_staff=True
        )
        self.user = get_user_model().objects.create_user(
            username="member", password="test-password-123"
        )
        self.login = Trigger.objects.get(slug="login")

    def authenticate_admin(self):
        response = self.client.post(
            "/api/auth/login/", {"username": "admin", "password": "test-password-123"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")

    def test_anonymous_and_nonstaff_cannot_manage(self):
        self.assertEqual(self.client.get("/api/triggers/").status_code, 401)
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.get("/api/triggers/").status_code, 403)
        self.assertEqual(self.client.post("/api/templates/", {}, format="json").status_code, 403)

    def test_admin_can_manage_templates(self):
        self.authenticate_admin()
        response = self.client.post("/api/templates/", {
            "trigger": self.login.pk,
            "channel": "email",
            "subject": "Welcome {{name}}",
            "body": "Hello {{name}}",
            "variable_mapping": {"name": "username"},
            "enabled": True,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        template_id = response.data["id"]
        response = self.client.patch(
            f"/api/templates/{template_id}/", {"enabled": False}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(NotificationTemplate.objects.get(pk=template_id).enabled)
        self.assertEqual(self.client.delete(f"/api/templates/{template_id}/").status_code, 204)

    def test_invalid_mapping_and_duplicate_are_rejected(self):
        self.authenticate_admin()
        payload = {
            "trigger": self.login.pk, "channel": "email",
            "subject": "Hi {{name}}", "body": "Welcome", "variable_mapping": {},
        }
        self.assertEqual(self.client.post("/api/templates/", payload, format="json").status_code, 400)
        payload["variable_mapping"] = {"name": "username"}
        self.assertEqual(self.client.post("/api/templates/", payload, format="json").status_code, 201)
        self.assertEqual(self.client.post("/api/templates/", payload, format="json").status_code, 400)

    def test_deleting_trigger_removes_templates_and_preserves_delivery_history(self):
        self.authenticate_admin()
        template = NotificationTemplate.objects.create(
            trigger=self.login, channel=Channel.EMAIL, body="Hello"
        )
        attempt = DeliveryAttempt.objects.create(
            template=template, channel=Channel.EMAIL, status=DeliveryAttempt.Status.ACCEPTED
        )
        response = self.client.delete(f"/api/triggers/{self.login.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(NotificationTemplate.objects.filter(pk=template.pk).exists())
        attempt.refresh_from_db()
        self.assertIsNone(attempt.template_id)

    def test_trigger_creation_and_stable_slug(self):
        self.authenticate_admin()
        response = self.client.post("/api/triggers/", {"slug": "order-placed", "name": "Order placed"}, format="json")
        self.assertEqual(response.status_code, 201)
        response = self.client.patch(f"/api/triggers/{response.data['id']}/", {"slug": "changed"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_logout_revokes_token(self):
        self.authenticate_admin()
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_invalid_login(self):
        self.assertEqual(self.client.post("/api/auth/login/", {"username": "admin", "password": "wrong"}, format="json").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login/", [], format="json").status_code, 400)
