from .delivery import deliver
from .models import NotificationProfile, NotificationTemplate, Trigger


def fire_trigger(slug, user):
    """Deliver enabled templates for a website event to its user."""
    trigger = Trigger.objects.filter(slug=slug).first()
    if trigger is None:
        return []
    profile = NotificationProfile.objects.filter(user=user).first()
    phone = profile.phone if profile else ""
    push_id = str(profile.push_subscription_id) if profile and profile.push_subscription_id else ""
    values = {
        "username": user.username,
        "email": user.email,
        "phone": phone,
        "trigger_name": trigger.name,
    }
    recipient = {"email": user.email, "phone": phone, "push_subscription_id": push_id}
    templates = trigger.templates.filter(enabled=True).select_related("trigger")
    return [deliver(template, recipient, values) for template in templates]
