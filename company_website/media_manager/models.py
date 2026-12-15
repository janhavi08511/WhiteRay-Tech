import os
import mimetypes
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import storages
from django.db import models
from django.utils.text import get_valid_filename
from django.utils.deconstruct import deconstructible


def validate_upload(file):
    allowed = {
        '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg',
        '.mp4', '.webm', '.mov', '.m4v',
        '.pdf', '.doc', '.docx',
    }
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in allowed:
        raise ValidationError('This file type is not allowed.')
    max_size = 100 * 1024 * 1024 if ext in {'.mp4', '.webm', '.mov', '.m4v'} else 10 * 1024 * 1024
    if file.size > max_size:
        raise ValidationError('File exceeds the 10 MB limit.')


@deconstructible
class StorageAlias:
    def __init__(self, alias):
        self.alias = alias

    def __getattr__(self, name):
        return getattr(storages[self.alias], name)


class MediaAsset(models.Model):
    file = models.FileField(
        upload_to='library/%Y/%m/',
        validators=[validate_upload],
        storage=StorageAlias('raw_media'),
    )
    name = models.CharField(max_length=255)
    alt_text = models.CharField(max_length=255, blank=True)
    file_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def save(self, *args, **kwargs):
        if self.file:
            if not self.name:
                self.name = get_valid_filename(os.path.basename(self.file.name))
            self.file_type = mimetypes.guess_type(self.file.name)[0] or ''
            self.size = self.file.size
            self.width = None
            self.height = None
            if self.file_type.startswith('image/') and not self.file.name.lower().endswith('.svg'):
                from PIL import Image, UnidentifiedImageError

                try:
                    with Image.open(self.file) as image:
                        self.width, self.height = image.size
                except (OSError, UnidentifiedImageError):
                    self.width = None
                    self.height = None
                finally:
                    self.file.seek(0)
        super().save(*args, **kwargs)
