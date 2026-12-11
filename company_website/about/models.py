from django.db import models


class AboutSection(models.Model):
    title = models.CharField(max_length=160)
    section_type = models.CharField(max_length=30, choices=[
        ('introduction','Introduction'), ('history','History'), ('mission','Mission'),
        ('vision','Vision'), ('values','Values'), ('achievement','Achievement'),
        ('statistics','Statistics'), ('why_choose','Why Choose Us'), ('process','Process'),
    ])
    content = models.TextField()
    image = models.ImageField(upload_to='about/', blank=True)
    data = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ('order',)
