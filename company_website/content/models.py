from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class ContentCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ContentTag(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Article(models.Model):
    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, unique=True, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='articles')
    author_display_name = models.CharField(
        max_length=160,
        blank=True,
        help_text='Public byline. Leave blank to use the linked CMS author.',
    )
    category = models.ForeignKey(ContentCategory, on_delete=models.SET_NULL, null=True, blank=True)
    tags = models.ManyToManyField(ContentTag, blank=True)
    featured_image = models.ImageField(upload_to='content/', blank=True)
    excerpt = models.CharField(max_length=500, blank=True)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=[('draft','Draft'),('published','Published')], default='draft')
    scheduled_at = models.DateTimeField(null=True, blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=160, blank=True)
    focus_keyword = models.CharField(
        max_length=120,
        blank=True,
        help_text='Primary search phrase for this article.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-published_at', '-created_at')
        indexes = [models.Index(fields=['status', 'published_at']), models.Index(fields=['slug'])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if self.status == 'published' and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def is_public(self):
        return self.status == 'published' and (not self.scheduled_at or self.scheduled_at <= timezone.now())
