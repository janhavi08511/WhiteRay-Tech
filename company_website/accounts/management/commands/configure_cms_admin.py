import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Create or update the single CMS administrator from environment configuration.'

    def handle(self, *args, **options):
        username = os.environ.get('CMS_ADMIN_USERNAME', '').strip()
        password = os.environ.get('CMS_ADMIN_PASSWORD', '')
        if not username or not password:
            raise CommandError('Set CMS_ADMIN_USERNAME and CMS_ADMIN_PASSWORD before running this command.')

        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': f'{username}@localhost',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
            },
        )
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        if not user.email:
            user.email = f'{username}@localhost'
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(
            'CMS administrator credentials configured.' if created else 'CMS administrator credentials updated.'
        ))
