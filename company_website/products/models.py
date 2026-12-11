from django.db import models
from django.utils.text import slugify


class Product(models.Model):
    CARD_VISUAL_CHOICES = [('cover', 'Cover image'), ('icon', 'Icon or logo')]

    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    logo = models.ImageField(upload_to='products/logos/', blank=True)
    icon_image = models.ImageField(upload_to='products/icons/', blank=True)
    card_visual = models.CharField(max_length=10, choices=CARD_VISUAL_CHOICES, default='cover')
    cover_image = models.ImageField(upload_to='products/', blank=True)
    short_description = models.CharField(max_length=300)
    description = models.TextField()
    features = models.JSONField(default=list, blank=True)
    technologies = models.JSONField(default=list, blank=True)
    category = models.CharField(max_length=100, blank=True)
    pricing = models.CharField(max_length=200, blank=True)
    demo_url = models.URLField(blank=True)
    documentation_url = models.URLField(blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=160, blank=True)
    featured = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=[('draft','Draft'),('published','Published')], default='draft')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('order', '-created_at')
        indexes = [models.Index(fields=['status', 'featured']), models.Index(fields=['slug'])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='products/gallery/')
    alt_text = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
