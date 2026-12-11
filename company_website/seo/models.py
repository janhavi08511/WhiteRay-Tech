from django.db import models


class SEOSettings(models.Model):
    title_suffix = models.CharField(max_length=100, blank=True)
    default_description = models.CharField(max_length=160, blank=True)
    default_keywords = models.CharField(max_length=255, blank=True)
    og_image = models.ImageField(upload_to='seo/', blank=True)
    robots_txt = models.TextField(default='User-agent: *\nAllow: /')
    page_metadata = models.JSONField(default=dict, blank=True)
