from django.db import migrations


PROCESS_STEPS = [
    (
        'Discovery and requirement analysis',
        'Clarify the people, workflows, data, constraints, and outcomes that define the problem.',
        21,
    ),
    (
        'Solution architecture and planning',
        'Choose a small, testable design and agree on interfaces, risks, and a delivery sequence.',
        22,
    ),
    (
        'Design and development',
        'Build accessible, maintainable features in reviewable increments with stakeholder feedback.',
        23,
    ),
    (
        'Testing and quality assurance',
        'Check expected behavior, edge cases, privacy, accessibility, and failure recovery before release.',
        24,
    ),
    (
        'Deployment and continuous support',
        'Release with monitoring, documentation, a rollback path, and a plan for ongoing improvement.',
        25,
    ),
]


def create_default_process_steps(apps, schema_editor):
    AboutSection = apps.get_model('about', 'AboutSection')
    if AboutSection.objects.filter(section_type='process').exists():
        return

    AboutSection.objects.bulk_create([
        AboutSection(
            title=title,
            section_type='process',
            content=content,
            order=order,
            active=True,
        )
        for title, content, order in PROCESS_STEPS
    ])


class Migration(migrations.Migration):

    dependencies = [
        ('about', '0002_alter_aboutsection_section_type'),
    ]

    operations = [
        migrations.RunPython(create_default_process_steps, migrations.RunPython.noop),
    ]
