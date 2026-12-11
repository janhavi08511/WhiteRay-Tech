from django.db import models


class NavigationItem(models.Model):
    label = models.CharField(max_length=80)
    url = models.CharField(max_length=300)
    parent = models.ForeignKey('self', null=True, blank=True, related_name='children', on_delete=models.CASCADE)
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    new_window = models.BooleanField(default=False)

    class Meta:
        ordering = ('order', 'label')
