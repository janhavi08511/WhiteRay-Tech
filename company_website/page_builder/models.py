from django.conf import settings
from django.db import models
from django.utils.text import slugify
from django.core.exceptions import ValidationError
from django.utils import timezone


class Page(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('archived', 'Archived'),
    ]
    TEMPLATE_CHOICES = [
        ('default', 'Default page'),
        ('landing', 'Landing page'),
        ('content', 'Content page'),
        ('contact', 'Contact page'),
    ]
    TYPE_CHOICES = [
        ('home', 'Home'), ('services', 'Services'), ('products', 'Products'),
        ('about', 'About'), ('team', 'Team'), ('contact', 'Contact'),
        ('careers', 'Careers'), ('portfolio', 'Portfolio'), ('pricing', 'Pricing'),
        ('case_studies', 'Case Studies'), ('faq', 'FAQ'),
        ('privacy', 'Privacy Policy'), ('terms', 'Terms and Conditions'),
        ('custom', 'Custom Page'),
    ]
    RESERVED_URLS = {
        '/','/admin/','/services/','/products/','/about/','/team/',
        '/content/','/media/','/static/',
    }

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    parent = models.ForeignKey('self', null=True, blank=True, related_name='children', on_delete=models.SET_NULL)
    url_path = models.CharField(max_length=240, unique=True, blank=True)
    description = models.TextField(blank=True)
    page_template = models.CharField(max_length=20, choices=TEMPLATE_CHOICES, default='default')
    page_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='custom')
    featured_image = models.ImageField(upload_to='pages/', blank=True)
    og_image = models.ImageField(upload_to='pages/og/', blank=True)
    seo_keywords = models.CharField(max_length=255, blank=True)
    navigation_visible = models.BooleanField(default=True)
    footer_visible = models.BooleanField(default=True)
    indexable = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='draft')
    publication_date = models.DateTimeField(default=timezone.now)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='authored_pages')
    draft_config = models.JSONField(default=dict, blank=True)
    published_config = models.JSONField(default=dict, blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=160, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('display_order', 'title')

    def clean(self):
        super().clean()
        if not self.url_path:
            self.url_path = f"/{self.slug or slugify(self.title)}/"
        if not self.url_path.startswith('/'):
            self.url_path = '/' + self.url_path
        if not self.url_path.endswith('/'):
            self.url_path += '/'
        if self.url_path in self.RESERVED_URLS:
            raise ValidationError({'url_path': 'This URL is reserved by the website.'})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if not self.url_path:
            self.url_path = f"/{self.slug}/"
        if not self.url_path.startswith('/'):
            self.url_path = '/' + self.url_path
        if not self.url_path.endswith('/'):
            self.url_path += '/'
        super().save(*args, **kwargs)


class PageRedirect(models.Model):
    old_path = models.CharField(max_length=240, unique=True)
    target_url = models.CharField(max_length=240, default='/')
    created_at = models.DateTimeField(auto_now_add=True)


class PageSection(models.Model):
    SECTION_TYPES = [
        ('hero','Hero'), ('heading','Heading'), ('text','Text'), ('image','Image'),
        ('image_text','Image + Text'), ('video','Video Embed'),
        ('services','Services Grid'), ('products','Products Grid'),
        ('team','Team Grid'), ('statistics','Statistics'), ('technology','Technology Stack'),
        ('clients','Client Logos'), ('cta','CTA'), ('testimonials','Testimonials'),
        ('faq','FAQ'), ('pricing','Pricing'), ('gallery','Gallery'),
        ('contact','Contact'), ('blog','Blog Listing'), ('content','Content Listing'),
        ('timeline','Timeline'), ('features','Features'), ('spacer','Spacer'),
        ('divider','Divider'),
    ]
    page = models.ForeignKey(Page, related_name='sections', on_delete=models.CASCADE)
    section_type = models.CharField(max_length=40, choices=SECTION_TYPES)
    heading = models.CharField(max_length=220, blank=True)
    subtitle = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='sections/', blank=True)
    config = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=0)
    enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ('order',)
        unique_together = ('page', 'order')


class SectionRevision(models.Model):
    page = models.ForeignKey(Page, related_name='revisions', on_delete=models.CASCADE)
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=200, blank=True)
