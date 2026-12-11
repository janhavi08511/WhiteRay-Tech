from django.apps import AppConfig
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.signals import post_migrate


def provision_configured_admin(sender, using, **kwargs):
    username = settings.CMS_ADMIN_USERNAME.strip()
    password = settings.CMS_ADMIN_PASSWORD
    if not username or not password:
        return

    user_model = get_user_model()
    manager = user_model._default_manager.db_manager(using)
    user, _ = manager.get_or_create(
        username=username,
        defaults={
            'email': f'{username}@localhost',
            'is_staff': True,
            'is_superuser': True,
            'is_active': True,
        },
    )
    user.is_staff = True
    user.is_superuser = True
    user.is_active = True
    if not user.email:
        user.email = f'{username}@localhost'
    user.set_password(password)
    user.save(using=using)


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'company_website.accounts'

    def ready(self):
        post_migrate.connect(
            provision_configured_admin,
            sender=self,
            dispatch_uid='accounts.provision_configured_admin',
        )
