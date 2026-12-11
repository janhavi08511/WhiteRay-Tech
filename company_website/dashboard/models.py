import uuid

from django.db import models
from django.conf import settings
from django.db.models import Q


class DashboardNotice(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class DeploymentRecord(models.Model):
    STATUS_CHOICES = [
        ('pending','Pending'), ('running','Running'), ('success','Success'),
        ('failed','Failed'), ('cancelled','Cancelled'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    branch = models.CharField(max_length=200, default='main')
    commit_id = models.CharField(max_length=100, blank=True)
    workflow = models.CharField(max_length=200, default='deploy.yml')
    started_by = models.ForeignKey('accounts.CustomUser', null=True, on_delete=models.SET_NULL)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    log_output = models.TextField(blank=True)
    run_url = models.URLField(blank=True)


class DemoContentRecord(models.Model):
    seed_key = models.CharField(max_length=180, unique=True)
    model_label = models.CharField(max_length=100)
    object_pk = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('seed_key',)


class ManagedContentDraft(models.Model):
    MODULE_CHOICES = [
        ('services', 'Services'),
        ('products', 'Products'),
        ('team', 'Team'),
        ('content', 'Articles'),
        ('about', 'About sections'),
        ('home', 'Homepage'),
        ('home_slides', 'Homepage slides'),
        ('settings', 'Site settings'),
        ('navigation', 'Navigation'),
        ('seo', 'SEO settings'),
    ]
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('unpublished', 'Unpublished'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.CharField(max_length=20, choices=MODULE_CHOICES)
    object_id = models.CharField(max_length=64, blank=True, default='')
    payload = models.JSONField(default=dict)
    state = models.CharField(max_length=12, choices=STATE_CHOICES, default='draft')
    is_deleted = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name='managed_content_drafts_created',
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name='managed_content_drafts_updated',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-updated_at',)
        constraints = [
            models.UniqueConstraint(
                fields=('module', 'object_id'),
                condition=~Q(object_id='') & Q(state='draft'),
                name='unique_active_manager_draft',
            ),
        ]


class ManagedContentRevision(models.Model):
    draft = models.ForeignKey(
        ManagedContentDraft,
        related_name='revisions',
        on_delete=models.CASCADE,
    )
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
