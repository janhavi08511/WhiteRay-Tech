from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from company_website.activity_logs.models import ActivityLog


class Command(BaseCommand):
    help = 'Delete activity logs older than 30 days.'

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=30)
        deleted_count, _ = ActivityLog.objects.filter(
            created_at__lt=cutoff,
        ).delete()
        self.stdout.write(
            self.style.SUCCESS(
                f'Deleted {deleted_count} activity log record(s) older than 30 days.'
            )
        )
