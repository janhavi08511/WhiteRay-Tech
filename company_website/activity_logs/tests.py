from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from company_website.activity_logs.models import ActivityLog


class CleanupActivityLogsCommandTests(TestCase):
    def test_deletes_only_logs_older_than_30_days(self):
        now = timezone.now()
        old_log = ActivityLog.objects.create(
            action='old',
            object_type='Test',
        )
        boundary_log = ActivityLog.objects.create(
            action='boundary',
            object_type='Test',
        )
        recent_log = ActivityLog.objects.create(
            action='recent',
            object_type='Test',
        )
        ActivityLog.objects.filter(pk=old_log.pk).update(
            created_at=now - timedelta(days=30, seconds=1),
        )
        ActivityLog.objects.filter(pk=boundary_log.pk).update(
            created_at=now - timedelta(days=30),
        )
        ActivityLog.objects.filter(pk=recent_log.pk).update(
            created_at=now - timedelta(days=29),
        )

        output = StringIO()
        with patch(
            'company_website.activity_logs.management.commands.cleanup_activity_logs.timezone.now',
            return_value=now,
        ):
            call_command('cleanup_activity_logs', stdout=output)

        self.assertFalse(ActivityLog.objects.filter(pk=old_log.pk).exists())
        self.assertTrue(ActivityLog.objects.filter(pk=boundary_log.pk).exists())
        self.assertTrue(ActivityLog.objects.filter(pk=recent_log.pk).exists())
        self.assertIn('Deleted 1 activity log record(s)', output.getvalue())
