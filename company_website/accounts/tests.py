from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from django.test import override_settings
from django.core.management import call_command
from company_website.accounts.models import CustomUser
from company_website.accounts.apps import provision_configured_admin
from company_website.services.models import Service
from company_website.content.models import Article
from company_website.dashboard.models import ManagedContentDraft


@override_settings(CMS_ADMIN_PASSWORD='StrongPass!123')
class CMsSecurityTests(TestCase):
    def setUp(self):
        self.author = CustomUser.objects.create_user(username='author', password='StrongPass!123')
        self.super_admin, _ = CustomUser.objects.get_or_create(
            username='admin',
            defaults={'is_staff': True, 'is_superuser': True, 'is_active': True},
        )
        self.super_admin.is_staff = True
        self.super_admin.is_superuser = True
        self.super_admin.is_active = True
        self.super_admin.set_password('StrongPass!123')
        self.super_admin.save()

    @override_settings(
        CMS_ADMIN_USERNAME='env-admin',
        CMS_ADMIN_PASSWORD='ConfiguredPass!123',
    )
    def test_post_migrate_provisions_admin_from_environment(self):
        provision_configured_admin(sender=None, using='default')
        admin = CustomUser.objects.get(username='env-admin')
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.check_password('ConfiguredPass!123'))

    def test_public_cannot_access_dashboard(self):
        response = self.client.get(reverse('dashboard_home'))
        self.assertEqual(response.status_code, 302)

    def test_admin_login_uses_custom_portal(self):
        response = self.client.get(reverse('admin_login'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Django administration')

    @override_settings(CMS_ADMIN_USERNAME='admin', CMS_ADMIN_PASSWORD='StrongPass!123')
    def test_only_configured_admin_can_login_and_login_page_does_not_reset_password(self):
        admin = CustomUser.objects.get(username='admin')
        admin.set_password('ExistingPass!123')
        admin.save(update_fields=['password'])
        self.client.get(reverse('admin_login'))
        admin.refresh_from_db()
        self.assertTrue(admin.check_password('ExistingPass!123'))
        admin.set_password('StrongPass!123')
        admin.save(update_fields=['password'])
        response = self.client.post(reverse('admin_login'), {
            'username': 'admin',
            'password': 'StrongPass!123',
        })
        self.assertEqual(response.status_code, 302)
        other = CustomUser.objects.create_superuser(
            username='other-admin', password='OtherPass!123'
        )
        self.client.logout()
        response = self.client.post(reverse('admin_login'), {
            'username': other.username,
            'password': 'OtherPass!123',
        })
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        self.assertTrue(other.is_active)

    @override_settings(CMS_ADMIN_USERNAME='admin', CMS_ADMIN_PASSWORD='RotatedEnvPass!123')
    def test_admin_can_login_with_database_password_when_environment_secret_differs(self):
        admin = CustomUser.objects.get(username='admin')
        admin.set_password('ExistingPass!123')
        admin.save(update_fields=['password'])

        response = self.client.post(reverse('admin_login'), {
            'username': 'admin',
            'password': 'ExistingPass!123',
        })

        self.assertEqual(response.status_code, 302)

    def test_admin_provisioning_hashes_password_and_preserves_other_accounts(self):
        other = CustomUser.objects.create_user(username='other-user', password='OtherPass!123')
        with patch.dict('os.environ', {
            'CMS_ADMIN_USERNAME': 'admin',
            'CMS_ADMIN_PASSWORD': 'NewStrongPass!123',
        }):
            call_command('configure_cms_admin', verbosity=0)
        admin = CustomUser.objects.get(username='admin')
        other.refresh_from_db()
        self.assertTrue(admin.check_password('NewStrongPass!123'))
        self.assertNotEqual(admin.password, 'NewStrongPass!123')
        self.assertTrue(other.is_active)

    def test_draft_service_is_not_public(self):
        service = Service.objects.create(title='Private Service', short_description='Draft', description='Hidden', status='draft')
        response = self.client.get(reverse('service_detail', args=[service.slug]))
        self.assertEqual(response.status_code, 404)

    def test_published_service_is_public(self):
        service = Service.objects.create(title='Public Service', short_description='Live', description='Visible', status='published')
        response = self.client.get(reverse('service_detail', args=[service.slug]))
        self.assertEqual(response.status_code, 200)

    def test_configured_admin_can_access_service_manager(self):
        self.client.login(username='admin', password='StrongPass!123')
        response = self.client.get(reverse('dashboard_list', args=['services']))
        self.assertEqual(response.status_code, 200)

    def test_article_author_is_assigned_on_create(self):
        self.client.login(username='admin', password='StrongPass!123')
        response = self.client.post(reverse('dashboard_create', args=['content']), {
            'title': 'Test article',
            'slug': 'test-article',
            'excerpt': 'Short',
            'body': 'Body',
        })
        self.assertEqual(response.status_code, 302)
        draft = ManagedContentDraft.objects.get(module='content', object_id='')
        self.client.post(reverse(
            'dashboard_managed_draft_publish',
            args=['content', draft.pk],
        ))
        self.assertEqual(Article.objects.get(title='Test article').author, self.super_admin)

    def test_public_api_excludes_drafts(self):
        Article.objects.create(
            title='Draft article', slug='draft-article', author=self.author,
            body='Private', status='draft',
        )
        response = self.client.get(reverse('api_content'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 0)
