import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


FONT_STACKS = (
    'Inter, system-ui, sans-serif',
    'Inter, sans-serif',
    'Arial, Helvetica, sans-serif',
    'Georgia, serif',
    'Trebuchet MS, sans-serif',
    'Verdana, sans-serif',
)


class ThemeSettings(models.Model):
    APPEARANCE_CHOICES = [
        ('light', 'Light'),
        ('dark', 'Dark'),
        ('custom', 'Custom brand'),
    ]
    FOOTER_LAYOUT_CHOICES = [
        ('multi_column', 'Multi-column'),
        ('simple', 'Simple'),
    ]
    SHADOW_CHOICES = [
        ('none', 'None'),
        ('subtle', 'Subtle'),
        ('medium', 'Medium'),
        ('strong', 'Strong'),
    ]
    PATTERN_CHOICES = [
        ('none', 'None'),
        ('dots', 'Dots'),
        ('grid', 'Grid'),
        ('network', 'Network'),
    ]

    name = models.CharField(max_length=100, default='WhiteRay theme')
    appearance = models.CharField(max_length=10, choices=APPEARANCE_CHOICES, default='light')
    primary_color = models.CharField(max_length=20, default='#2563eb')
    secondary_color = models.CharField(max_length=20, default='#123d78')
    accent_color = models.CharField(max_length=20, default='#38bdf8')
    dark_background_color = models.CharField(max_length=20, default='#071b3a')
    light_background_color = models.CharField(max_length=20, default='#e0f2fe')
    background_color = models.CharField(max_length=20, default='#ffffff')
    text_color = models.CharField(max_length=20, default='#0f172a')
    secondary_text_color = models.CharField(max_length=20, default='#475569')
    border_color = models.CharField(max_length=20, default='#dbe5f0')
    button_color = models.CharField(max_length=20, default='#2563eb')
    button_hover_color = models.CharField(max_length=20, default='#1d4ed8')
    font_family = models.CharField(max_length=100, default='Inter, system-ui, sans-serif')
    heading_font_family = models.CharField(max_length=100, default='Inter, system-ui, sans-serif')
    heading_weight = models.PositiveSmallIntegerField(
        default=700, validators=[MinValueValidator(400), MaxValueValidator(900)]
    )
    body_weight = models.PositiveSmallIntegerField(
        default=400, validators=[MinValueValidator(300), MaxValueValidator(700)]
    )
    base_font_size = models.PositiveSmallIntegerField(
        default=16, validators=[MinValueValidator(14), MaxValueValidator(20)]
    )
    heading_scale = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('1.15'),
        validators=[MinValueValidator(Decimal('1.00')), MaxValueValidator(Decimal('1.35'))],
    )
    line_height = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('1.60'),
        validators=[MinValueValidator(Decimal('1.20')), MaxValueValidator(Decimal('2.00'))],
    )
    content_max_width = models.PositiveSmallIntegerField(
        default=1240, validators=[MinValueValidator(960), MaxValueValidator(1600)]
    )
    section_spacing = models.PositiveSmallIntegerField(
        default=88, validators=[MinValueValidator(40), MaxValueValidator(160)]
    )
    container_padding = models.PositiveSmallIntegerField(
        default=24, validators=[MinValueValidator(12), MaxValueValidator(48)]
    )
    card_radius = models.PositiveSmallIntegerField(
        default=16, validators=[MinValueValidator(0), MaxValueValidator(32)]
    )
    button_radius = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(0), MaxValueValidator(24)]
    )
    header_height = models.PositiveSmallIntegerField(
        default=80, validators=[MinValueValidator(60), MaxValueValidator(112)]
    )
    footer_layout_style = models.CharField(
        max_length=20, choices=FOOTER_LAYOUT_CHOICES, default='multi_column'
    )
    animations_enabled = models.BooleanField(default=True)
    gradients_enabled = models.BooleanField(default=True)
    hover_transitions_enabled = models.BooleanField(default=True)
    shadow_intensity = models.CharField(max_length=10, choices=SHADOW_CHOICES, default='subtle')
    background_pattern_style = models.CharField(
        max_length=10, choices=PATTERN_CHOICES, default='network'
    )
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ('-active', '-pk')

    def clean(self):
        super().clean()
        color_fields = (
            'primary_color', 'secondary_color', 'accent_color', 'dark_background_color',
            'light_background_color', 'background_color', 'text_color',
            'secondary_text_color', 'border_color', 'button_color', 'button_hover_color',
        )
        errors = {}
        for field_name in color_fields:
            value = getattr(self, field_name, '')
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', value or ''):
                errors[field_name] = 'Enter a six-digit hexadecimal color, such as #2563EB.'
        for field_name in ('font_family', 'heading_font_family'):
            if getattr(self, field_name, '') not in FONT_STACKS:
                errors[field_name] = 'Choose a supported system font stack.'
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.name
