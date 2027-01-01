import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .models import Channel, DeliveryAttempt

PLACEHOLDER = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


class DeliveryError(Exception):
    """A safe, operator-facing delivery error."""


def post_json(url, headers, payload):
    request = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json", **headers},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        raise DeliveryError(f"Provider returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise DeliveryError("Could not reach the provider or read its response.") from exc


def get_json(url, headers):
    request = Request(url, headers={"Accept": "application/json", **headers})
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        raise DeliveryError(f"Provider returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise DeliveryError("Could not reach the provider or read its response.") from exc


def render(template, values):
    def replace(match):
        key = match.group(1)
        source = template.variable_mapping.get(key)
        if not source or source not in values or values[source] is None or values[source] == "":
            raise DeliveryError(f"Missing value for placeholder {key}.")
        return str(values[source])

    return PLACEHOLDER.sub(replace, template.subject), PLACEHOLDER.sub(replace, template.body)


def send_email(template, recipient, subject, body, values):
    if settings.EMAIL_PROVIDER == "brevo":
        return send_brevo(template, recipient, subject, body)
    if settings.EMAIL_PROVIDER != "postmark":
        raise DeliveryError("Unsupported email provider.")
    if not settings.POSTMARKAPP_TOKEN or not settings.POSTMARK_FROM_EMAIL:
        raise DeliveryError("Postmark is not configured.")
    if not recipient.get("email"):
        raise DeliveryError("An email recipient is required.")
    result = post_json("https://api.postmarkapp.com/email", {
        "X-Postmark-Server-Token": settings.POSTMARKAPP_TOKEN,
    }, {
        "From": settings.POSTMARK_FROM_EMAIL,
        "To": recipient["email"],
        "Subject": subject or template.trigger.name,
        "TextBody": body,
        "MessageStream": "outbound",
    })
    if result.get("ErrorCode", 0) != 0 or not result.get("MessageID"):
        raise DeliveryError("Postmark rejected the message.")
    return result["MessageID"]


def send_brevo(template, recipient, subject, body):
    if not settings.BREVO_API_KEY or not settings.BREVO_FROM_EMAIL:
        raise DeliveryError("Brevo is not configured.")
    if not recipient.get("email"):
        raise DeliveryError("An email recipient is required.")
    result = post_json("https://api.brevo.com/v3/smtp/email", {
        "api-key": settings.BREVO_API_KEY,
    }, {
        "sender": {"email": settings.BREVO_FROM_EMAIL, "name": "SignalDesk"},
        "to": [{"email": recipient["email"]}],
        "subject": subject or template.trigger.name,
        "textContent": body,
    })
    if not result.get("messageId"):
        raise DeliveryError("Brevo rejected the message.")
    return result["messageId"]


def send_whatsapp(template, recipient, subject, body, values):
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.PHONE_NUMBER_ID:
        raise DeliveryError("WhatsApp is not configured.")
    if not recipient.get("phone"):
        raise DeliveryError("A phone recipient is required.")
    if not template.whatsapp_template_name or template.whatsapp_status != "APPROVED":
        raise DeliveryError("An approved WhatsApp template is required.")
    # Meta's positional parameters follow the order of first appearance in the body.
    keys = list(dict.fromkeys(PLACEHOLDER.findall(template.body)))
    components = []
    if keys:
        components.append({"type": "body", "parameters": [
            {"type": "text", "text": str(values[template.variable_mapping[key]])} for key in keys
        ]})
    message_template = {
        "name": template.whatsapp_template_name,
        "language": {"code": template.whatsapp_language},
    }
    if components:
        message_template["components"] = components
    result = post_json(
        f"https://graph.facebook.com/{settings.WHATSAPP_GRAPH_VERSION}/{settings.PHONE_NUMBER_ID}/messages",
        {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
        {"messaging_product": "whatsapp", "to": recipient["phone"].lstrip("+"),
         "type": "template", "template": message_template},
    )
    messages = result.get("messages", [])
    if not messages or not messages[0].get("id"):
        raise DeliveryError("WhatsApp did not accept the message.")
    return messages[0]["id"]


def send_web_push(template, recipient, subject, body, values):
    if not settings.ONESIGNAL_APP_ID or not settings.ONESIGNAL_REST_API_KEY:
        raise DeliveryError("OneSignal is not configured.")
    if not recipient.get("push_subscription_id"):
        raise DeliveryError("A browser subscription ID is required.")
    result = post_json("https://api.onesignal.com/notifications", {
        "Authorization": f"Key {settings.ONESIGNAL_REST_API_KEY}",
    }, {
        "app_id": settings.ONESIGNAL_APP_ID,
        "target_channel": "push",
        "include_subscription_ids": [recipient["push_subscription_id"]],
        "isAnyWeb": True,
        "headings": {"en": subject or template.trigger.name},
        "contents": {"en": body},
    })
    if not result.get("id"):
        raise DeliveryError("OneSignal did not accept the message.")
    return result["id"]


SENDERS = {
    Channel.EMAIL: send_email,
    Channel.WHATSAPP: send_whatsapp,
    Channel.WEB_PUSH: send_web_push,
}


def deliver(template, recipient, values):
    """Send one message and record provider acceptance or failure."""
    try:
        subject, body = render(template, values)
        sender = SENDERS.get(template.channel)
        if sender is None:
            raise DeliveryError("Unsupported channel.")
        message_id = sender(template, recipient, subject, body, values)
    except DeliveryError as exc:
        return DeliveryAttempt.objects.create(
            template=template, channel=template.channel,
            status=DeliveryAttempt.Status.FAILED, error=str(exc)[:255],
        )
    return DeliveryAttempt.objects.create(
        template=template, channel=template.channel,
        status=DeliveryAttempt.Status.ACCEPTED, provider_message_id=str(message_id)[:255],
    )
