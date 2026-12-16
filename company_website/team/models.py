from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator

from company_website.image_settings import ImageDisplaySettings


class TeamMember(ImageDisplaySettings):
    name = models.CharField(max_length=120)
    profile_image = models.ImageField(upload_to='team/', blank=True)
    image_preset = models.CharField(
        max_length=12,
        choices=ImageDisplaySettings._meta.get_field('image_preset').choices,
        default='team',
    )
    image_aspect_ratio = models.CharField(
        max_length=8,
        choices=ImageDisplaySettings._meta.get_field('image_aspect_ratio').choices,
        default='1-1',
    )
    image_vertical_alignment = models.CharField(
        max_length=6,
        choices=ImageDisplaySettings._meta.get_field('image_vertical_alignment').choices,
        default='top',
    )
    image_position_y = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text='Optional focal point from 0% (top) to 100% (bottom).',
    )
    image_width = models.PositiveSmallIntegerField(
        default=180,
        validators=[MinValueValidator(1), MaxValueValidator(2400)],
    )
    image_height = models.PositiveSmallIntegerField(
        default=180,
        validators=[MinValueValidator(1), MaxValueValidator(2400)],
    )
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
