import uuid

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("gamificacao", "0008_regeneracao_vidas"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="respostatentativa",
            name="unique_questao_por_tentativa",
        ),
        migrations.AddField(
            model_name="respostatentativa",
            name="request_key",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
