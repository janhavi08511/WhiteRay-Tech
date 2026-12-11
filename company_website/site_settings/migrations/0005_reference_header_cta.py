from django.db import migrations


def set_reference_header_cta(apps, schema_editor):
    SiteSettings = apps.get_model('site_settings', 'SiteSettings')
    default_labels = {'Let’s talk', "Let's talk"}

    for site in SiteSettings.objects.all():
        if site.header_cta_text in default_labels and site.header_cta_url == '/contact/':
            site.header_cta_text = 'Get Started'
            site.save(update_fields=['header_cta_text'])


class Migration(migrations.Migration):

    dependencies = [
        ('navigation', '0002_seed_reference_menu'),
        ('site_settings', '0004_sitesettings_footer_contact_heading_and_more'),
    ]

    operations = [
        migrations.RunPython(set_reference_header_cta, migrations.RunPython.noop),
    ]
