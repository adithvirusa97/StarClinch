from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Channel, NotificationTemplate, Trigger


@override_settings(WHATSAPP_ACCESS_TOKEN="test", WHATSAPP_BUSINESS_ACCOUNT_ID="123")
class WhatsAppTemplateTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="admin", is_staff=True)
        self.client.force_authenticate(user=self.admin)
        self.template = NotificationTemplate.objects.create(
            trigger=Trigger.objects.get(slug="login"), channel=Channel.WHATSAPP,
            body="Hello {{name}}, your email is {{email}}.",
            variable_mapping={"name": "username", "email": "email"},
        )
        self.url = f"/api/templates/{self.template.pk}/"

    def test_publish_sync_and_invalidate_on_edit(self):
        with patch("alerts.whatsapp_templates.post_json", return_value={"id": "123", "status": "PENDING"}) as post:
            response = self.client.post(self.url + "publish-whatsapp/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["whatsapp_status"], "PENDING")
        component = post.call_args.args[2]["components"][0]
        self.assertEqual(component["text"], "Hello {{1}}, your email is {{2}}.")
        self.assertEqual(component["example"]["body_text"], [["Alex", "alex@example.com"]])
        name = response.data["whatsapp_template_name"]
        with patch("alerts.whatsapp_templates.get_json", return_value={
            "data": [{"name": name, "language": "en_US", "status": "APPROVED"}]
        }):
            response = self.client.post(self.url + "sync-whatsapp/")
        self.assertEqual(response.data["whatsapp_status"], "APPROVED")
        response = self.client.patch(self.url, {"body": "Hi {{name}}, {{email}}"}, format="json")
        self.assertEqual(response.data["whatsapp_status"], "DRAFT")
        self.assertEqual(response.data["whatsapp_template_name"], "")

    def test_cannot_sync_unpublished_or_publish_twice(self):
        self.assertEqual(self.client.post(self.url + "sync-whatsapp/").status_code, 400)
        self.template.whatsapp_template_name = "existing"
        self.template.save()
        self.assertEqual(self.client.post(self.url + "publish-whatsapp/").status_code, 409)

    def test_nonstaff_cannot_publish(self):
        self.client.force_authenticate(user=get_user_model().objects.create_user(username="member"))
        self.assertEqual(self.client.post(self.url + "publish-whatsapp/").status_code, 403)

    @override_settings(WHATSAPP_BUSINESS_ACCOUNT_ID="")
    def test_missing_configuration(self):
        self.assertEqual(self.client.post(self.url + "publish-whatsapp/").status_code, 502)
