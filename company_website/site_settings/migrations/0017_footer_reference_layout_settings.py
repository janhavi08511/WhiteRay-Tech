import company_website.site_settings.models
from django.db import migrations, models


def update_existing_footer_headings(apps, schema_editor):
    SiteSettings = apps.get_model('site_settings', 'SiteSettings')
    queryset = SiteSettings.objects.using(schema_editor.connection.alias)
    queryset.filter(footer_explore_heading='Explore').update(footer_explore_heading='Company')
    queryset.filter(footer_projects_heading='Projects').update(footer_projects_heading='Products')


class Migration(migrations.Migration):

    dependencies = [
        ('site_settings', '0016_sitesettings_footer_logo_background_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='sitesettings',
            name='footer_explore_heading',
            field=models.CharField(blank=True, default='Company', max_length=80),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='footer_projects_heading',
            field=models.CharField(blank=True, default='Products', max_length=80),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_company_links',
            field=models.JSONField(
                blank=True,
                default=company_website.site_settings.models.default_footer_company_links,
                help_text='Enter a JSON list of up to 8 objects, each with a label and a local path or HTTPS URL.',
                validators=[company_website.site_settings.models.validate_footer_company_links],
            ),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_copyright_text',
            field=models.CharField(blank=True, default='All rights reserved.', max_length=180),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_privacy_label',
            field=models.CharField(blank=True, default='Privacy Policy', max_length=80),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_privacy_url',
            field=models.CharField(
                blank=True,
                help_text='Leave blank to show the label without a link.',
                max_length=300,
                validators=[company_website.site_settings.models.validate_site_url],
            ),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_terms_label',
            field=models.CharField(blank=True, default='Terms of Service', max_length=80),
        ),
        migrations.AddField(
            model_name='sitesettings',
            name='footer_terms_url',
            field=models.CharField(
                blank=True,
                help_text='Leave blank to show the label without a link.',
                max_length=300,
                validators=[company_website.site_settings.models.validate_site_url],
            ),
        ),
        migrations.RunPython(update_existing_footer_headings, migrations.RunPython.noop),
    ]
