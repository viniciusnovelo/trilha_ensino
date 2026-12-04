import uuid

from django.db import migrations, models


def preencher_request_keys(apps, schema_editor):
    RespostaTentativa = apps.get_model("gamificacao", "RespostaTentativa")
    banco = schema_editor.connection.alias

    for resposta in RespostaTentativa.objects.using(banco).filter(
        request_key__isnull=True
    ).iterator():
        RespostaTentativa.objects.using(banco).filter(
            pk=resposta.pk
        ).update(request_key=uuid.uuid4())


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
            field=models.UUIDField(
                null=True,
                blank=True,
                editable=False,
            ),
        ),
        migrations.RunPython(
            preencher_request_keys,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="respostatentativa",
            name="request_key",
            field=models.UUIDField(
                default=uuid.uuid4,
                editable=False,
                unique=True,
            ),
        ),
    ]
