from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


IMAGE_PRESET_CHOICES = [
    ('custom', 'Custom'),
    ('team', 'Team portrait'),
]

IMAGE_FIT_CHOICES = [
    ('cover', 'Cover'),
    ('contain', 'Contain'),
    ('original', 'Original proportions'),
]

IMAGE_ASPECT_CHOICES = [
    ('original', 'Original'),
    ('1-1', '1:1 square'),
    ('4-3', '4:3 landscape'),
    ('16-9', '16:9 widescreen'),
]

IMAGE_HORIZONTAL_CHOICES = [
    ('left', 'Left'),
    ('center', 'Center'),
    ('right', 'Right'),
]

IMAGE_VERTICAL_CHOICES = [
    ('top', 'Top'),
    ('center', 'Center'),
    ('bottom', 'Bottom'),
]

IMAGE_COLOR_VALIDATOR = RegexValidator(
    regex=r'^#[0-9a-fA-F]{6}$',
    message='Enter a six-digit hexadecimal color, such as #FFFFFF.',
)


class ImageDisplaySettings(models.Model):
    image_preset = models.CharField(
        max_length=12,
        choices=IMAGE_PRESET_CHOICES,
        default='custom',
        help_text='Choose a display preset, then adjust the settings below if needed.',
    )
    image_fit = models.CharField(max_length=8, choices=IMAGE_FIT_CHOICES, default='cover')
    image_aspect_ratio = models.CharField(
        max_length=8,
        choices=IMAGE_ASPECT_CHOICES,
        default='original',
    )
    image_horizontal_alignment = models.CharField(
        max_length=6,
        choices=IMAGE_HORIZONTAL_CHOICES,
        default='center',
    )
    image_vertical_alignment = models.CharField(
        max_length=6,
        choices=IMAGE_VERTICAL_CHOICES,
        default='center',
    )
    image_position_x = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text='Optional focal point from 0% (left) to 100% (right).',
    )
    image_position_y = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text='Optional focal point from 0% (top) to 100% (bottom).',
    )
    image_width = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(2400)],
        help_text='Optional display width in pixels; leave blank to use the responsive container.',
    )
    image_height = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(2400)],
        help_text='Optional display height in pixels; leave blank to use the responsive container.',
    )
    image_border_radius = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(200)],
        help_text='Optional corner radius in pixels.',
    )
    image_background_color = models.CharField(
        max_length=7,
        blank=True,
        validators=[IMAGE_COLOR_VALIDATOR],
        help_text='Optional background color, useful behind transparent images.',
    )

    class Meta:
        abstract = True
