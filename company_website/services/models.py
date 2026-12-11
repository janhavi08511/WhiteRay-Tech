from django.db import models
from django.utils.text import slugify


class Service(models.Model):
    CARD_VISUAL_CHOICES = [('cover', 'Cover image'), ('icon', 'Icon')]

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    short_description = models.CharField(max_length=300)
    description = models.TextField()
    icon = models.CharField(max_length=80, blank=True)
    icon_image = models.ImageField(upload_to='services/icons/', blank=True)
    card_visual = models.CharField(max_length=10, choices=CARD_VISUAL_CHOICES, default='cover')
    cover_image = models.ImageField(upload_to='services/', blank=True)
    technologies = models.JSONField(default=list, blank=True)
    features = models.JSONField(default=list, blank=True)
    benefits = models.JSONField(default=list, blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=160, blank=True)
    order = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=[('draft','Draft'),('published','Published')], default='draft')
    featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('order', '-created_at')
        indexes = [models.Index(fields=['status', 'featured']), models.Index(fields=['slug'])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
