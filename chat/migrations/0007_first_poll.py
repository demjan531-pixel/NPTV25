from django.db import migrations


def first_poll(apps, schema_editor):
    apps.get_model("chat", "Poll").objects.using(schema_editor.connection.alias).get_or_create(
        question="Куда идём после пар?",
        first="За шаурмой",
        second="На катку",
        third="Домой, я уже в куртке",
    )


class Migration(migrations.Migration):
    dependencies = [("chat", "0006_community_hub")]
    operations = [migrations.RunPython(first_poll, migrations.RunPython.noop)]
