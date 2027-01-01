from django.db import migrations


def seed_triggers(apps, schema_editor):
    Trigger = apps.get_model("alerts", "Trigger")
    for slug, name in [("login", "Login"), ("logout", "Logout")]:
        Trigger.objects.using(schema_editor.connection.alias).get_or_create(
            slug=slug, defaults={"name": name}
        )


class Migration(migrations.Migration):
    dependencies = [("alerts", "0001_initial")]
    operations = [migrations.RunPython(seed_triggers, migrations.RunPython.noop)]
