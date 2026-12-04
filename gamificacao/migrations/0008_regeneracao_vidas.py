from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("gamificacao", "0007_resposta_dinamica"),
    ]

    operations = [
        migrations.AddField(
            model_name="perfilusuario",
            name="proxima_vida_em",
            field=models.DateTimeField(
                blank=True,
                help_text="Instante previsto para recuperar o próximo coração.",
                null=True,
            ),
        ),
    ]
