import re
from urllib.parse import urlencode
from uuid import uuid4

from django.conf import settings

from .delivery import DeliveryError, PLACEHOLDER, get_json, post_json


def graph_endpoint():
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_BUSINESS_ACCOUNT_ID:
        raise DeliveryError("WhatsApp template management is not configured.")
    return (
        f"https://graph.facebook.com/{settings.WHATSAPP_GRAPH_VERSION}/"
        f"{settings.WHATSAPP_BUSINESS_ACCOUNT_ID}/message_templates"
    )


def graph_headers():
    return {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}


def publish_template(template):
    endpoint = graph_endpoint()
    keys = list(dict.fromkeys(PLACEHOLDER.findall(template.body)))
    positions = {key: index + 1 for index, key in enumerate(keys)}
    body = PLACEHOLDER.sub(lambda match: "{{" + str(positions[match.group(1)]) + "}}", template.body)
    component = {"type": "BODY", "text": body}
    if keys:
        samples = {
            "username": "Alex", "email": "alex@example.com",
            "phone": "+15551234567", "trigger_name": "Login",
        }
        component["example"] = {
            "body_text": [[samples[template.variable_mapping[key]] for key in keys]]
        }
    slug = re.sub(r"[^a-z0-9_]", "_", template.trigger.slug.lower())[:40]
    name = f"{slug}_{uuid4().hex}"
    result = post_json(endpoint, graph_headers(), {
        "name": name, "language": template.whatsapp_language,
        "category": "UTILITY", "components": [component],
    })
    if not result.get("id"):
        raise DeliveryError("Meta did not create the template.")
    template.whatsapp_template_name = name
    template.whatsapp_status = result.get("status", "PENDING")
    template.save(update_fields=["whatsapp_template_name", "whatsapp_status", "updated_at"])


def sync_template(template):
    endpoint = graph_endpoint()
    query = urlencode({
        "name": template.whatsapp_template_name,
        "fields": "name,status,language",
    })
    result = get_json(f"{endpoint}?{query}", graph_headers())
    for item in result.get("data", []):
        if (item.get("name") == template.whatsapp_template_name
                and item.get("language") == template.whatsapp_language):
            template.whatsapp_status = item.get("status", "UNKNOWN")
            template.save(update_fields=["whatsapp_status", "updated_at"])
            return
    raise DeliveryError("The published template was not found in the WhatsApp account.")
