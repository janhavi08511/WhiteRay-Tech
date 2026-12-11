import json

from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user
from company_website.accounts.models import CustomUser
from company_website.products.models import Product
from company_website.services.models import Service
from .models import Page
from company_website.dashboard.views import PageManagerForm


@override_settings(
    CMS_ADMIN_USERNAME='builder-admin',
    CMS_ADMIN_PASSWORD='TestPass!123',
)
class PageManagerTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_superuser(
            username='builder-admin', email='audit@example.com', password='TestPass!123'
        )
        self.client.force_login(self.user)

    def test_create_page_persists_normalized_url(self):
        page = Page.objects.create(title='Our Portfolio', slug='our-portfolio')
        self.assertEqual(page.url_path, '/our-portfolio/')

    def test_duplicate_url_is_rejected_by_form(self):
        Page.objects.create(title='Existing', slug='existing', url_path='/existing/')
        form = PageManagerForm(data={
            'title': 'Duplicate', 'slug': 'duplicate', 'url_path': '/existing/',
            'description': '', 'page_template': 'default', 'page_type': 'custom',
            'seo_title': '', 'seo_description': '', 'seo_keywords': '',
            'navigation_visible': True, 'footer_visible': True,
            'display_order': 0, 'status': 'draft', 'publication_date': '2026-12-09T14:00',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('url_path', form.errors)

    def test_published_page_is_public_and_draft_is_hidden(self):
        page = Page.objects.create(
            title='Pricing', slug='pricing', url_path='/pricing/',
            status='published',
        )
        response = self.client.get('/pricing/')
        self.assertEqual(response.status_code, 200, response.content)
        page.status = 'draft'
        page.save(update_fields=['status'])
        response = self.client.get('/pricing/')
        self.assertEqual(response.status_code, 404)

    def test_dynamic_service_and_product_actions_link_to_contact(self):
        Service.objects.create(
            title='Published service',
            slug='published-service',
            short_description='Service summary',
            description='Service details',
            status='published',
        )
        Product.objects.create(
            name='Published product',
            slug='published-product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )
        Page.objects.create(
            title='Catalog',
            slug='catalog',
            url_path='/catalog/',
            status='published',
            published_config={'sections': [
                {'type': 'services', 'enabled': True, 'config': {}},
                {'type': 'products', 'enabled': True, 'config': {}},
            ]},
        )

        response = self.client.get('/catalog/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<a href="/contact/">Explore service</a>', html=False)
        self.assertContains(response, '<a href="/contact/">View product</a>', html=False)

    def test_page_lifecycle_and_preview_require_dashboard_access(self):
        page = Page.objects.create(title='Careers', slug='careers', url_path='/careers/')
        publish = self.client.post(reverse('page_manager_publish', kwargs={'pk': page.pk}))
        self.assertEqual(publish.status_code, 302)
        page.refresh_from_db()
        self.assertEqual(page.status, 'published')
        preview = self.client.get(reverse('page_manager_preview', kwargs={'pk': page.pk}))
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.headers.get('X-Frame-Options'), 'SAMEORIGIN')

    def test_visual_studio_draft_save(self):
        page = Page.objects.create(title='Studio', slug='studio', url_path='/studio/')
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data='{"sections":[{"type":"hero","heading":"Hello","subtitle":"World","enabled":true}]}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        page.refresh_from_db()
        self.assertIn('Hello', page.draft_config['sections'][0]['heading'])

    def test_visual_studio_page_uses_authenticated_public_template_preview(self):
        page = Page.objects.create(title='Editor', slug='editor', url_path='/editor/')
        response = self.client.get(reverse('visual_studio', kwargs={'pk': page.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="site-preview"')
        self.assertContains(response, 'id="section-hover-image"')
        self.assertContains(response, 'id="section-background-image"')
        self.assertContains(response, 'id="section-font-family"')
        self.assertContains(response, 'iframe.src = iframe.src;')
        self.assertNotContains(response, 'iframe.contentWindow.location.reload()')
        self.assertContains(response, reverse('page_manager_preview', kwargs={'pk': page.pk}))

    def test_visual_studio_saves_and_renders_image_and_font_styles(self):
        page = Page.objects.create(title='Styled page', slug='styled-page', url_path='/styled-page/')
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data=(
                '{"sections":[{"type":"image_text","heading":"Styled section",'
                '"config":{"image_url":"/media/main.jpg","hover_image_url":"/media/hover.jpg",'
                '"background_image_url":"/media/background.jpg","font_family":"georgia",'
                '"font_size":24,"bold":true,"italic":true}}]}'
            ),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)

        page.refresh_from_db()
        config = page.draft_config['sections'][0]['config']
        self.assertEqual(config['hover_image_url'], '/media/hover.jpg')
        self.assertEqual(config['background_image_url'], '/media/background.jpg')
        self.assertEqual(config['font_family'], 'georgia')
        self.assertTrue(config['bold'])
        self.assertTrue(config['italic'])

        preview = self.client.get(reverse('page_manager_preview', kwargs={'pk': page.pk}))
        self.assertContains(preview, 'font-georgia layout-center')
        self.assertContains(preview, 'dynamic-section--bold dynamic-section--italic')
        self.assertContains(preview, 'font-size:24px')
        self.assertContains(preview, 'src="/media/hover.jpg"')
        self.assertContains(preview, 'src="/media/background.jpg"')

    def test_visual_studio_component_settings_are_validated_and_rendered(self):
        page = Page.objects.create(title='Component page', slug='component-page', url_path='/component-page/')
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data=(
                '{"sections":[{"type":"gallery","heading":"Gallery","config":{'
                '"animation":"fade-up","animation_duration":700,"stagger":120,'
                '"hover_effect":"zoom","image_zoom":112,"hide_mobile":true,'
                '"padding_top":24,"overlay_color":"#123456","overlay_opacity":30,'
                '"slider_autoplay":false,"slider_interval":5000,"slider_direction":"right",'
                '"slider_transition_speed":800,'
                '"items_text":"Office | First image | /media/office.jpg | /gallery/office"}}]}'
            ),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)

        page.refresh_from_db()
        config = page.draft_config['sections'][0]['config']
        self.assertEqual(config['animation'], 'fade-up')
        self.assertEqual(config['animation_duration'], 700)
        self.assertEqual(config['items'][0]['image_url'], '/media/office.jpg')
        self.assertEqual(config['slider_direction'], 'right')

        preview = self.client.get(reverse('page_manager_preview', kwargs={'pk': page.pk}))
        self.assertContains(preview, 'data-animate="fade-up"')
        self.assertContains(preview, 'hide-mobile')
        self.assertContains(preview, 'data-carousel-autoplay="false"')
        self.assertContains(preview, 'src="/media/office.jpg"')

    def test_visual_studio_rejects_unsupported_animation_and_video_urls(self):
        page = Page.objects.create(title='Safe components', slug='safe-components', url_path='/safe-components/')
        for config in (
            {'animation': 'run-javascript'},
            {'video_url': 'https://example.com/embed/unsafe'},
            {'image_zoom': 500},
        ):
            response = self.client.post(
                reverse('page_draft_save', kwargs={'pk': page.pk}),
                data=json.dumps({'sections': [{'type': 'video', 'config': config}]}),
                content_type='application/json',
            )
            self.assertEqual(response.status_code, 400)
        page.refresh_from_db()
        self.assertEqual(page.draft_config, {})

    def test_previous_revision_restores_as_private_draft_until_published(self):
        page = Page.objects.create(
            title='Versioned page',
            slug='versioned-page',
            url_path='/versioned-page/',
            status='published',
            published_config={'sections': [{
                'type': 'text', 'heading': 'Published copy',
                'description': '', 'enabled': True, 'config': {},
            }]},
            draft_config={'sections': [{
                'type': 'text', 'heading': 'Draft copy',
                'description': '', 'enabled': True, 'config': {},
            }]},
        )
        from .models import SectionRevision

        revision = SectionRevision.objects.create(
            page=page,
            snapshot={'sections': [{
                'type': 'text', 'heading': 'Earlier revision',
                'description': '', 'enabled': True, 'config': {},
            }]},
            created_by=self.user,
            note='Earlier saved version',
        )

        response = self.client.post(reverse(
            'page_revision_restore',
            kwargs={'pk': page.pk, 'revision_pk': revision.pk},
        ))

        self.assertRedirects(response, reverse('visual_studio', kwargs={'pk': page.pk}))
        page.refresh_from_db()
        self.assertEqual(page.draft_config['sections'][0]['heading'], 'Earlier revision')
        self.assertEqual(page.published_config['sections'][0]['heading'], 'Published copy')
        self.assertTrue(page.revisions.filter(note=f'Restored from revision #{revision.pk}').exists())
        public = self.client.get('/versioned-page/')
        self.assertContains(public, 'Published copy')
        self.assertNotContains(public, 'Earlier revision')

        self.client.post(reverse('page_manager_publish', kwargs={'pk': page.pk}))
        public = self.client.get('/versioned-page/')
        self.assertContains(public, 'Earlier revision')

    def test_visual_studio_rejects_unsafe_background_image_url(self):
        page = Page.objects.create(title='Unsafe image', slug='unsafe-image', url_path='/unsafe-image/')
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data='{"sections":[{"type":"text","config":{"background_image_url":"javascript:alert(1)"}}]}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        page.refresh_from_db()
        self.assertEqual(page.draft_config, {})

    def test_visual_draft_does_not_replace_published_snapshot(self):
        page = Page.objects.create(
            title='Published Studio',
            slug='published-studio',
            url_path='/published-studio/',
            status='published',
            published_config={'sections': [{
                'type': 'text', 'heading': 'Live version', 'subtitle': '',
                'description': 'Published content', 'enabled': True, 'config': {},
            }]},
        )
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data='{"sections":[{"type":"text","heading":"Draft version","description":"Draft only"}]}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        public = self.client.get('/published-studio/')
        self.assertContains(public, 'Live version')
        self.assertNotContains(public, 'Draft version')

    def test_studio_rejects_unregistered_component_without_saving(self):
        page = Page.objects.create(title='Strict Studio', slug='strict-studio', url_path='/strict-studio/')
        response = self.client.post(
            reverse('page_draft_save', kwargs={'pk': page.pk}),
            data='{"sections":[{"type":"arbitrary_code","heading":"bad"}]}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        page.refresh_from_db()
        self.assertEqual(page.draft_config, {})

    def test_preview_uses_public_template_and_escapes_section_markup(self):
        page = Page.objects.create(
            title='Preview',
            slug='preview-safe',
            url_path='/preview-safe/',
            draft_config={'sections': [{
                'type': 'text', 'heading': 'Draft heading',
                'description': '<script>bad()</script>', 'enabled': True, 'config': {},
            }]},
        )
        response = self.client.get(reverse('page_manager_preview', kwargs={'pk': page.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Draft heading')
        self.assertContains(response, '&lt;script&gt;bad()&lt;/script&gt;')
        self.assertNotContains(response, '<script>bad()</script>')

    def test_sitemap_includes_only_published_indexable_non_scheduled_pages(self):
        Page.objects.create(
            title='Indexed', slug='indexed', url_path='/indexed/',
            status='published', indexable=True,
        )
        Page.objects.create(
            title='No Index', slug='no-index', url_path='/no-index/',
            status='published', indexable=False,
        )
        Page.objects.create(
            title='Scheduled', slug='scheduled', url_path='/scheduled/',
            status='published', indexable=True, scheduled_at='2999-01-01T00:00:00Z',
        )
        response = self.client.get(reverse('sitemap'))
        self.assertContains(response, '/indexed/')
        self.assertNotContains(response, '/no-index/')
        self.assertNotContains(response, '/scheduled/')
