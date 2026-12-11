from django.db import models
from django.core.exceptions import ValidationError
from urllib.parse import urlsplit
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator


HOME_SLIDE_COLOR_VALIDATOR = RegexValidator(
    regex=r'^#[0-9a-fA-F]{6}$',
    message='Enter a six-digit hexadecimal color, such as #FFFFFF.',
)


def validate_relationship_logo_url(value):
    value = str(value or '').strip()
    if not value:
        return
    if value.startswith('/') and not value.startswith('//') and '\\' not in value:
        return
    parsed = urlsplit(value)
    if parsed.scheme == 'https' and parsed.netloc and not parsed.username and not parsed.password:
        return
    raise ValidationError('Use a local path or HTTPS URL.')


def validate_relationship_tags(value):
    if not isinstance(value, list) or len(value) > 6:
        raise ValidationError('Enter a list of no more than 6 tags.')
    for index, tag in enumerate(value, start=1):
        if not isinstance(tag, str) or not tag.strip() or len(tag) > 80:
            raise ValidationError(f'Tag {index} must be a non-empty string of 80 characters or fewer.')


class HomePage(models.Model):
    hero_heading = models.CharField(max_length=220, default='Build software that moves your business forward')
    hero_subtitle = models.CharField(max_length=400, default='Modern digital products, engineering, and support.')
    hero_image = models.ImageField(upload_to='home/', blank=True)
    hero_background_image = models.ImageField(
        upload_to='home/backgrounds/',
        blank=True,
        verbose_name='Fallback hero background (used when no slides are active)',
    )
    primary_cta_text = models.CharField(max_length=80, default='Explore Services')
    primary_cta_url = models.CharField(max_length=300, default='/services/')
    secondary_cta_text = models.CharField(max_length=80, default='Contact Us')
    secondary_cta_url = models.CharField(max_length=300, default='/contact/')
    introduction = models.TextField(blank=True)
    featured_services = models.BooleanField(default=True)
    featured_products = models.BooleanField(default=True)
    featured_about = models.BooleanField(default=True)
    featured_team = models.BooleanField(default=True)
    products_section_eyebrow = models.CharField(max_length=80, blank=True, default='')
    products_section_heading = models.CharField(max_length=220, blank=True, default='')
    products_section_description = models.CharField(max_length=500, blank=True, default='')
    products_section_button_text = models.CharField(max_length=80, default='View all products', blank=True)
    hero_slider_autoplay = models.BooleanField(default=True)
    hero_slider_interval = models.PositiveSmallIntegerField(
        default=6000, validators=[MinValueValidator(2000), MaxValueValidator(15000)]
    )
    hero_slider_transition_speed = models.PositiveSmallIntegerField(
        default=650, validators=[MinValueValidator(100), MaxValueValidator(2000)]
    )
    hero_slider_statistics = models.JSONField(default=list, blank=True)
    hero_slider_direction = models.CharField(
        max_length=5,
        choices=[('left', 'Left'), ('right', 'Right')],
        default='left',
    )


class HomeHeroSlide(models.Model):
    home = models.ForeignKey(HomePage, related_name='hero_slides', on_delete=models.CASCADE)
    heading = models.CharField(max_length=220)
    subtitle = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='home/slides/')
    primary_cta_text = models.CharField(max_length=80, blank=True, default='Explore Services')
    primary_cta_url = models.CharField(max_length=300, blank=True, default='/services/')
    secondary_cta_text = models.CharField(max_length=80, blank=True, default='Contact Us')
    secondary_cta_url = models.CharField(max_length=300, blank=True, default='/contact/')
    secondary_cta_background_color = models.CharField(
        max_length=7,
        blank=True,
        default='#ffffff',
        validators=[HOME_SLIDE_COLOR_VALIDATOR],
        help_text='Background color for the second button. Default: white (#FFFFFF).',
    )
    secondary_cta_text_color = models.CharField(
        max_length=7,
        blank=True,
        default='#0f172a',
        validators=[HOME_SLIDE_COLOR_VALIDATOR],
        help_text='Text color for the second button. Default: dark navy (#0F172A).',
    )
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ('order', 'pk')

    def __str__(self):
        return self.heading


class ClientPartner(models.Model):
    KIND_CHOICES = [
        ('client', 'Client'),
        ('partner', 'Partner'),
    ]

    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    name = models.CharField(max_length=160)
    logo = models.ImageField(upload_to='home/relationships/', blank=True)
    logo_url = models.CharField(
        max_length=500,
        blank=True,
        verbose_name='Logo URL',
        help_text='Optional local path or HTTPS URL. An uploaded logo takes precedence.',
        validators=[validate_relationship_logo_url],
    )
    description = models.CharField(max_length=500, blank=True)
    tags = models.JSONField(
        default=list,
        blank=True,
        help_text='Optional list of short partner tags, for example ["Cloud infrastructure", "SaaS"].',
        validators=[validate_relationship_tags],
    )
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('kind', 'order', 'pk')
        verbose_name = 'client or partner'
        verbose_name_plural = 'clients and partners'

    def __str__(self):
        return self.name
