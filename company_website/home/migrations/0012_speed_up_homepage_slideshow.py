from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


def speed_up_existing_homepages(apps, schema_editor):
    HomePage = apps.get_model('home', 'HomePage')
    HomePage.objects.using(schema_editor.connection.alias).update(
        hero_slider_interval=1500,
        hero_slider_transition_speed=400,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('home', '0011_alter_homeheroslide_secondary_cta_background_color_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='homepage',
            name='hero_slider_interval',
            field=models.PositiveSmallIntegerField(
                default=1500,
                validators=[MinValueValidator(1000), MaxValueValidator(15000)],
            ),
        ),
        migrations.AlterField(
            model_name='homepage',
            name='hero_slider_transition_speed',
            field=models.PositiveSmallIntegerField(
                default=400,
                validators=[MinValueValidator(100), MaxValueValidator(2000)],
            ),
        ),
        migrations.RunPython(speed_up_existing_homepages, migrations.RunPython.noop),
    ]
