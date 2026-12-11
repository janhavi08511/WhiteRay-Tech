from django.db import models


class TeamMember(models.Model):
    name = models.CharField(max_length=120)
    profile_image = models.ImageField(upload_to='team/', blank=True)
    designation = models.CharField(max_length=120)
    department = models.CharField(max_length=120, blank=True)
    biography = models.TextField(blank=True)
    skills = models.JSONField(default=list, blank=True)
    linkedin_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    email = models.EmailField(blank=True)
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ('order', 'name')
