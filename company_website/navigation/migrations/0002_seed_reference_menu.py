from django.db import migrations


MENU_ITEMS = [
    ('Home', '/', 1),
    ('Services', '/services/', 2),
    ('Products', '/products/', 3),
    ('About', '/about/', 4),
    ('Team', '/team/', 5),
    ('Contact', '/contact/', 6),
]


def seed_reference_menu(apps, schema_editor):
    NavigationItem = apps.get_model('navigation', 'NavigationItem')

    for label, url, order in MENU_ITEMS:
        item = NavigationItem.objects.filter(
            parent__isnull=True,
            url=url,
        ).first()

        if item is None:
            NavigationItem.objects.create(
                label=label,
                url=url,
                order=order,
                active=True,
            )
            continue

        changed_fields = []
        if url == '/products/' and item.label == 'Projects':
            item.label = 'Products'
            changed_fields.append('label')
        if url == '/team/' and item.label == 'Team' and item.order == 4:
            item.order = order
            changed_fields.append('order')
        if url == '/contact/' and item.label == 'Contact' and item.order == 5:
            item.order = order
            changed_fields.append('order')
        if changed_fields:
            item.save(update_fields=changed_fields)


class Migration(migrations.Migration):

    dependencies = [
        ('navigation', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_reference_menu, migrations.RunPython.noop),
    ]
