from django.db import migrations


def rename_projects_menu_item(apps, schema_editor):
    NavigationItem = apps.get_model('navigation', 'NavigationItem')
    NavigationItem.objects.filter(
        url='/products/',
        label='Projects',
    ).update(label='Products')


class Migration(migrations.Migration):

    dependencies = [
        ('navigation', '0002_seed_reference_menu'),
    ]

    operations = [
        migrations.RunPython(
            rename_projects_menu_item,
            migrations.RunPython.noop,
        ),
    ]
