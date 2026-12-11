from django.db import migrations


DEFAULT_PROCESS_STEPS = [
    (
        21,
        'Discovery and requirement analysis',
        'Clarify the people, workflows, data, constraints, and outcomes that define the problem.',
        'Discovery',
        'Understanding your business objectives',
    ),
    (
        22,
        'Solution architecture and planning',
        'Choose a small, testable design and agree on interfaces, risks, and a delivery sequence.',
        'Strategy',
        'Crafting the perfect solution architecture',
    ),
    (
        23,
        'Design and development',
        'Build accessible, maintainable features in reviewable increments with stakeholder feedback.',
        'Development',
        'Building with cutting-edge technologies',
    ),
    (
        24,
        'Testing and quality assurance',
        'Check expected behavior, edge cases, privacy, accessibility, and failure recovery before release.',
        'Quality Assurance',
        'Rigorous testing and quality assurance',
    ),
    (
        25,
        'Deployment and continuous support',
        'Release with monitoring, documentation, a rollback path, and a plan for ongoing improvement.',
        'Delivery',
        'Launching and supporting your success',
    ),
]


def update_default_process_steps(apps, schema_editor):
    AboutSection = apps.get_model('about', 'AboutSection')
    for order, old_title, old_content, new_title, new_content in DEFAULT_PROCESS_STEPS:
        step = AboutSection.objects.filter(
            section_type='process',
            order=order,
            title=old_title,
        ).first()
        if not step:
            continue
        fields = []
        if step.title == old_title:
            step.title = new_title
            fields.append('title')
        if step.content == old_content:
            step.content = new_content
            fields.append('content')
        if fields:
            step.save(update_fields=fields)


class Migration(migrations.Migration):

    dependencies = [
        ('about', '0003_seed_process_steps'),
    ]

    operations = [
        migrations.RunPython(update_default_process_steps, migrations.RunPython.noop),
    ]
