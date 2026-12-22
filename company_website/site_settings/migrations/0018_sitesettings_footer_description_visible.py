from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('site_settings', '0017_footer_reference_layout_settings'),
    ]

    operations = [
        migrations.AddField(
            model_name='sitesettings',
            name='footer_description_visible',
            field=models.BooleanField(default=False, verbose_name='Show footer description'),
        ),
    ]
