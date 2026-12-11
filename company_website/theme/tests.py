from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .forms import THEME_FORM_FIELDS, ThemeSettingsForm
from .models import ThemeSettings


@override_settings(
    CMS_ADMIN_USERNAME='theme-admin',
    CMS_ADMIN_PASSWORD='StrongPass!123',
)
class ThemeWorkflowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username='theme-admin',
            email='theme-admin@example.test',
            password='StrongPass!123',
        )
        self.editor = user_model.objects.create_user(
            username='theme-editor',
            password='StrongPass!123',
        )
        self.active_theme = ThemeSettings.objects.create(
            name='Published',
            primary_color='#123456',
            active=True,
        )
        self.draft_theme = ThemeSettings.objects.create(
            name='Draft',
            primary_color='#abcdef',
            active=False,
        )

    def test_only_configured_admin_can_manage_themes(self):
        anonymous = Client()
        response = anonymous.get(reverse('theme_manager'))
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.editor)
        response = self.client.get(reverse('theme_manager'))
        self.assertEqual(response.status_code, 404)

    def test_draft_preview_is_private_and_uses_public_templates(self):
        public_response = Client().get('/')
        self.assertContains(public_response, '--brand-primary:#123456;')
        self.assertNotContains(public_response, '#abcdef')
        self.assertNotContains(public_response, 'Private theme preview')

        self.client.force_login(self.admin)
        response = self.client.post(reverse('theme_preview', args=[self.draft_theme.pk]))
        self.assertRedirects(response, reverse('home'))
        preview_response = self.client.get('/')
        self.assertContains(preview_response, '--brand-primary:#abcdef;')
        self.assertContains(preview_response, 'Private theme preview')
        self.assertContains(preview_response, 'name="csrfmiddlewaretoken"')

        self.client.post(reverse('theme_preview_exit'))
        self.assertNotContains(self.client.get('/'), '#abcdef')

    def test_publishing_switches_the_single_active_theme(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('theme_publish', args=[self.draft_theme.pk]))

        self.assertRedirects(response, reverse('theme_manager'))
        self.active_theme.refresh_from_db()
        self.draft_theme.refresh_from_db()
        self.assertFalse(self.active_theme.active)
        self.assertTrue(self.draft_theme.active)
        self.assertEqual(ThemeSettings.objects.filter(active=True).count(), 1)

    def test_reset_activates_defaults_and_keeps_saved_drafts(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('theme_reset'))

        self.assertRedirects(response, reverse('theme_manager'))
        self.draft_theme.refresh_from_db()
        default_theme = ThemeSettings.objects.get(active=True)
        self.assertEqual(default_theme.name, 'WhiteRay default')
        self.assertEqual(default_theme.primary_color, '#2563eb')
        self.assertFalse(self.draft_theme.active)
        self.assertEqual(ThemeSettings.objects.filter(active=True).count(), 1)

    def test_theme_form_rejects_non_hex_colors(self):
        defaults = ThemeSettings()
        data = {
            field_name: getattr(defaults, field_name)
            for field_name in THEME_FORM_FIELDS
        }
        data['name'] = 'Invalid color'
        data['primary_color'] = 'blue; background: red'

        form = ThemeSettingsForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn('primary_color', form.errors)

    def test_published_theme_cannot_be_edited_as_a_draft(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('theme_edit', args=[self.active_theme.pk]))

        self.assertEqual(response.status_code, 404)

    def test_theme_draft_can_be_deleted_without_deleting_active_theme(self):
        self.client.force_login(self.admin)
        manager = self.client.get(reverse('theme_manager'))
        self.assertContains(manager, reverse('theme_delete', args=[self.draft_theme.pk]))
        edit_form = self.client.get(reverse('theme_edit', args=[self.draft_theme.pk]))
        self.assertContains(edit_form, reverse('theme_delete', args=[self.draft_theme.pk]))

        confirm = self.client.get(reverse('theme_delete', args=[self.draft_theme.pk]))
        self.assertContains(confirm, 'The active website theme will not change.')
        response = self.client.post(reverse('theme_delete', args=[self.draft_theme.pk]))

        self.assertRedirects(response, reverse('theme_manager'))
        self.assertFalse(ThemeSettings.objects.filter(pk=self.draft_theme.pk).exists())
        self.active_theme.refresh_from_db()
        self.assertTrue(self.active_theme.active)
        self.assertEqual(ThemeSettings.objects.filter(active=True).count(), 1)

        self.assertEqual(
            self.client.post(reverse('theme_delete', args=[self.active_theme.pk])).status_code,
            404,
        )
