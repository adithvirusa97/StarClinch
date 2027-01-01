import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the initial admin from environment variables, if configured."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if not any([username, email, password]):
            return
        if not all([username, email, password]):
            raise CommandError("Set all three DJANGO_SUPERUSER variables or leave them unset.")
        users = get_user_model().objects
        existing = users.filter(username=username).first()
        if existing:
            if not existing.is_staff or not existing.is_superuser:
                raise CommandError("The configured username already belongs to a non-superuser.")
            return
        user = get_user_model()(username=username, email=email)
        validate_password(password, user)
        users.create_superuser(username=username, email=email, password=password)
        self.stdout.write("Created the initial administrator.")
