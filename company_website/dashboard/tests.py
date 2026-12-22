import json
import tempfile
from pathlib import Path
from io import StringIO
from unittest.mock import patch

from cloudinary.exceptions import NotAllowed
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from company_website.about.models import AboutSection
from company_website.accounts.models import CustomUser
from company_website.dashboard.models import (
    DeploymentRecord,
    DemoContentRecord,
    ManagedContentDraft,
    ManagedContentRevision,
)
from company_website.home.models import ClientPartner, HomeHeroSlide, HomePage
from company_website.media_manager.models import MediaAsset
from company_website.page_builder.models import (
    Page,
    PageRedirect,
    PageSection,
    SectionRevision,
)
from company_website.products.models import Product
from company_website.services.models import Service
from company_website.content.models import Article
from company_website.theme.models import ThemeSettings
from company_website.site_settings.models import ContactInquiry, SiteSettings
from company_website.team.models import TeamMember
from company_website.dashboard.seed_demo_data import SERVICES
from company_website.navigation.models import NavigationItem


@override_settings(
    CMS_ADMIN_USERNAME='module-admin',
    CMS_ADMIN_PASSWORD='StrongPass!123',
)
class DashboardModuleTests(TestCase):
    def setUp(self):
        self.ordinary_user = CustomUser.objects.create_user(
            username='module-editor', password='StrongPass!123'
        )
        self.admin = CustomUser.objects.create_superuser(
            username='module-admin', password='StrongPass!123'
        )

    @staticmethod
    def service_form_data(title):
        return {
            'title': title,
            'slug': 'managed-service',
            'short_description': f'{title} summary',
            'description': f'{title} details',
            'card_visual': 'cover',
            'order': '0',
        }

    def test_ordinary_account_cannot_access_dashboard(self):
        self.client.force_login(self.ordinary_user)
        response = self.client.get(reverse('dashboard_home'))
        self.assertEqual(response.status_code, 404)

    def test_sidebar_hides_animated_icons_and_navigation_pages(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('dashboard_home'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Animated Icons')
        self.assertNotContains(response, 'Navigation Manager')
        self.assertNotContains(response, 'Content Manager')
        self.assertNotContains(response, 'Theme Settings')
        self.assertNotContains(response, 'SEO Manager')
        self.assertContains(response, 'Contact Manager')

        settings_form = self.client.get(
            reverse('dashboard_create', args=['settings']),
        )

        self.assertEqual(settings_form.status_code, 200)
        self.assertContains(settings_form, 'Footer Logo Display')
        self.assertContains(settings_form, 'Footer logo width (px)')
        self.assertContains(settings_form, 'Footer logo background')

    def test_new_page_is_added_to_the_end_of_the_navigation(self):
        self.client.force_login(self.admin)
        NavigationItem.objects.create(label='Home', url='/', order=0)
        NavigationItem.objects.create(label='Contact', url='/contact/', order=1)
        last_order = NavigationItem.objects.filter(parent=None).order_by(
            '-order',
        ).values_list('order', flat=True).first()
        expected_order = 0 if last_order is None else last_order + 1
        title = 'A' * 90
        create_form = self.client.get(reverse('page_manager_create'))
        self.assertEqual(
            create_form.context['form']['display_order'].value(),
            expected_order,
        )
        self.assertEqual(
            create_form.context['form'].fields['display_order'].label,
            'Navbar position',
        )

        response = self.client.post(reverse('page_manager_create'), {
            'title': title,
            'slug': 'rightmost-custom-page',
            'url_path': '/rightmost-custom-page/',
            'page_template': 'default',
            'page_type': 'custom',
            'navigation_visible': 'on',
            'footer_visible': 'on',
            'indexable': 'on',
            'display_order': str(expected_order),
            'status': 'published',
            'publication_date': '2026-12-11T12:00',
        })

        self.assertRedirects(response, reverse('page_manager_list'))
        page = Page.objects.get(slug='rightmost-custom-page')
        navigation_item = NavigationItem.objects.get(url=page.url_path)
        self.assertEqual(page.display_order, expected_order)
        self.assertEqual(navigation_item.order, expected_order)
        self.assertEqual(navigation_item.label, f'{"A" * 77}...')
        self.assertEqual(
            NavigationItem.objects.order_by('-order').first(),
            navigation_item,
        )

        homepage = self.client.get(reverse('home'))
        markup = homepage.content.decode()
        self.assertIn('href="/rightmost-custom-page/"', markup)
        self.assertGreater(
            markup.index(f'>{navigation_item.label}</a>'),
            markup.index('>Contact</a>'),
        )

    def test_new_page_uses_the_selected_navbar_position(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('page_manager_create'), {
            'title': 'Positioned page',
            'slug': 'positioned-page',
            'url_path': '/positioned-page/',
            'page_template': 'default',
            'page_type': 'custom',
            'navigation_visible': 'on',
            'footer_visible': 'on',
            'indexable': 'on',
            'display_order': '3',
            'status': 'published',
            'publication_date': '2026-12-11T12:00',
        })

        self.assertRedirects(response, reverse('page_manager_list'))
        page = Page.objects.get(slug='positioned-page')
        navigation_item = NavigationItem.objects.get(url=page.url_path)
        self.assertEqual(page.display_order, 3)
        self.assertEqual(navigation_item.order, 3)

    def test_deleting_page_removes_it_from_public_site_and_navigation(self):
        self.client.force_login(self.admin)
        page = Page.objects.create(
            title='Page to remove',
            slug='page-to-remove',
            url_path='/page-to-remove/',
            status='published',
        )
        PageSection.objects.create(page=page, section_type='text')
        NavigationItem.objects.create(
            label=page.title,
            url=page.url_path,
        )

        confirmation = self.client.get(
            reverse('page_manager_delete', args=[page.pk]),
        )
        self.assertEqual(confirmation.status_code, 200)

        response = self.client.post(
            reverse('page_manager_delete', args=[page.pk]),
        )

        self.assertRedirects(response, reverse('page_manager_list'))
        self.assertFalse(Page.objects.filter(pk=page.pk).exists())
        self.assertFalse(PageSection.objects.filter(page_id=page.pk).exists())
        self.assertFalse(NavigationItem.objects.filter(url=page.url_path).exists())
        self.assertTrue(PageRedirect.objects.filter(
            old_path=page.url_path,
            target_url='/',
        ).exists())

        homepage = self.client.get(reverse('home'))
        self.assertNotContains(homepage, 'href="/page-to-remove/"')
        self.assertNotContains(
            self.client.get(reverse('sitemap')),
            '/page-to-remove/',
        )
        self.assertRedirects(
            self.client.get(page.url_path),
            reverse('home'),
            status_code=301,
        )

    def test_contact_manager_edits_contact_content_without_changing_layout(self):
        self.client.force_login(self.admin)
        site = SiteSettings.objects.create()
        contact_page = Page.objects.create(
            title='Contact Us',
            slug='contact',
            url_path='/contact/',
            page_type='contact',
            status='published',
        )
        PageSection.objects.create(page=contact_page, section_type='contact')
        career_page = Page.objects.create(
            title='Careers',
            slug='careers',
            url_path='/careers/',
            page_type='careers',
            status='published',
        )

        manager_url = reverse('contact_manager')
        manager = self.client.get(manager_url)
        self.assertEqual(manager.status_code, 200)
        self.assertContains(manager, 'name="contact_page_heading"')
        self.assertContains(manager, 'name="contact_information_heading"')
        self.assertContains(manager, 'name="contact_submit_button_text"')
        settings_form = self.client.get(
            reverse('dashboard_edit', args=['settings', site.pk])
        )
        self.assertNotContains(settings_form, 'name="contact_page_heading"')

        response = self.client.post(manager_url, {
            'contact_page_hero_visible': 'on',
            'contact_page_eyebrow': 'LET US TALK',
            'contact_page_heading': 'Talk to our team',
            'contact_page_heading_accent': 'today',
            'contact_page_description': 'Tell us about your project.',
            'contact_information_heading': 'Reach our team',
            'contact_email': 'hello@example.test',
            'phone_number': '+1-555-0100',
            'office_address': 'Nashik, Maharashtra',
            'contact_phone_label': 'Call',
            'contact_email_label': 'Email us',
            'contact_location_label': 'Visit',
            'contact_hours_label': 'Office hours',
            'contact_hours_details': 'Mon-Fri: 9AM-6PM',
            'contact_map_visible': 'on',
            'contact_map_embed_url': 'https://www.google.com/maps/embed?pb=example',
            'contact_message_heading': 'Send a request',
            'contact_captcha_label': 'Security check',
            'contact_submit_button_text': 'Submit inquiry',
        })

        self.assertRedirects(response, manager_url)
        site.refresh_from_db()
        self.assertEqual(site.contact_page_heading, 'Talk to our team')
        self.assertEqual(site.contact_email, 'hello@example.test')
        self.assertEqual(site.contact_submit_button_text, 'Submit inquiry')

        public_contact = self.client.get('/contact/')
        self.assertEqual(public_contact.status_code, 200)
        self.assertContains(public_contact, 'contact-page-hero')
        self.assertContains(public_contact, 'contact-layout')
        self.assertContains(public_contact, 'contact-form-card')
        self.assertContains(public_contact, 'Talk to our team')
        self.assertContains(public_contact, 'hello@example.test')

        page_manager = self.client.get(reverse('page_manager_list'))
        self.assertContains(page_manager, 'Careers')
        self.assertNotContains(page_manager, 'Contact Us')
        self.assertContains(
            self.client.get(reverse('page_manager_edit', args=[career_page.pk])),
            'Delete page',
        )
        create_page_form = self.client.get(reverse('page_manager_create'))
        self.assertNotIn(
            'contact',
            dict(create_page_form.context['form'].fields['page_type'].choices),
        )
        self.assertEqual(
            self.client.get(reverse('page_manager_edit', args=[contact_page.pk])).status_code,
            404,
        )

    def test_super_admin_can_open_deployment_manager(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('deployment_manager'))
        self.assertEqual(response.status_code, 200)

    def test_super_admin_can_open_inquiry_manager(self):
        self.client.force_login(self.admin)
        inquiry = ContactInquiry.objects.create(
            name='Taylor Example',
            email='taylor@example.test',
            service_interest='A project inquiry',
            message='Please contact me.',
        )

        response = self.client.get(reverse('dashboard_list', args=['inquiries']))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'dashboard-responsive.css')
        self.assertContains(
            response,
            f'href="{reverse("dashboard_edit", args=["inquiries", inquiry.pk])}">Open</a>',
        )
        self.assertNotContains(response, '>Edit</a>')

    def test_super_admin_can_open_home_slides_manager(self):
        self.client.force_login(self.admin)
        HomePage.objects.create()

        response = self.client.get(reverse('dashboard_list', args=['home_slides']))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Home Slides Manager')
        self.assertContains(response, 'Manage the homepage slideshow')
        self.assertContains(response, 'Home Manager')
        create = self.client.get(reverse('dashboard_create', args=['home_slides']))
        self.assertEqual(create.status_code, 200)
        self.assertContains(create, 'Create Home Slides')
        self.assertContains(create, 'Badge text')
        self.assertContains(create, 'wide 16:9 image')
        self.assertContains(create, 'name="secondary_cta_background_color"')
        self.assertContains(create, 'name="secondary_cta_text_color"')
        self.assertContains(create, 'value="#0b1730"')
        self.assertContains(create, 'value="#67e8f9"')
        self.assertContains(create, 'type="color"')

    def test_super_admin_can_create_clients_and_partners(self):
        self.client.force_login(self.admin)
        listing = self.client.get(reverse('dashboard_list', args=['relationships']))
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, 'Clients &amp; Partners Manager')

        response = self.client.post(
            reverse('dashboard_create', args=['relationships']),
            {
                'kind': 'partner',
                'name': 'Managed Cloud Partner',
                'description': 'Reliable cloud infrastructure.',
                'tags': '["Multi-cloud", "SaaS"]',
                'order': '1',
                'active': 'on',
            },
        )

        self.assertRedirects(response, reverse('dashboard_list', args=['relationships']))
        self.assertTrue(
            ClientPartner.objects.filter(
                kind='partner',
                name='Managed Cloud Partner',
                tags=['Multi-cloud', 'SaaS'],
            ).exists()
        )

    def test_home_slider_and_header_footer_settings_render_on_public_site(self):
        home = HomePage.objects.create(
            hero_slider_autoplay=False,
            hero_slider_interval=9000,
            hero_slider_transition_speed=850,
            hero_slider_direction='right',
        )
        HomeHeroSlide.objects.create(
            home=home,
            heading='First controlled slide',
            image='home/slides/first.jpg',
        )
        HomeHeroSlide.objects.create(
            home=home,
            heading='Second controlled slide',
            image='home/slides/second.jpg',
            order=1,
        )
        SiteSettings.objects.create(
            header_notice='Service update',
            header_cta_text='Book a consultation',
            header_cta_url='/contact/',
            footer_explore_heading='Discover',
            footer_services_heading='Our capabilities',
            footer_projects_heading='Case work',
            footer_contact_heading='Talk to us',
        )

        response = self.client.get('/')

        self.assertContains(response, 'data-carousel-autoplay="false"')
        self.assertContains(response, 'data-carousel-interval="9000"')
        self.assertContains(response, 'data-carousel-direction="right"')
        self.assertContains(response, 'data-carousel-transition="850"')
        self.assertContains(response, 'Service update')
        self.assertContains(response, 'Book a consultation')
        self.assertContains(response, 'Discover')
        self.assertContains(response, 'Our capabilities')
        self.assertContains(response, 'Case work')
        self.assertContains(response, 'Talk to us')

        self.client.force_login(self.admin)
        settings_form = self.client.get(reverse('dashboard_create', args=['settings']))
        home_form = self.client.get(reverse('dashboard_create', args=['home']))
        self.assertContains(settings_form, 'header_cta_text')
        self.assertContains(settings_form, 'footer_contact_heading')
        self.assertContains(settings_form, 'footer_company_links')
        self.assertContains(settings_form, 'footer_service_links')
        self.assertContains(settings_form, 'footer_product_links')
        self.assertContains(settings_form, 'footer_location_text')
        self.assertContains(settings_form, 'footer_description_visible')
        self.assertContains(settings_form, 'footer_privacy_url')
        self.assertContains(home_form, 'hero_slider_transition_speed')

    def test_three_supplied_home_slides_autoplay_every_two_seconds(self):
        home = HomePage.objects.create(
            hero_slider_autoplay=True,
            hero_slider_interval=2000,
            hero_slider_direction='left',
            hero_slider_statistics=[
                {'value': '50+', 'label': 'Projects Completed'},
                {'value': '50+', 'label': 'Happy Clients'},
                {'value': '100+', 'label': 'Man Experience'},
            ],
        )
        specs = [
            {
                'heading': 'Your Data, Amplified by AI',
                'subtitle': 'SYSTEMS THAT TURN INFORMATION INTO INSIGHT',
                'description': 'Make your organization’s data instantly searchable and conversational. Our RAG-powered systems combine retrieval intelligence with optimized LLMs to deliver context-aware answers, grounded in your real content — secure, private, and accurate.',
                'primary': 'Discover Knowledge AI',
                'secondary': 'Start Your Pilot Project',
                'image': 'b1.png',
            },
            {
                'heading': 'AI That Understands Your Business',
                'subtitle': 'TRANSFORM DATA, DOCUMENTS & DECISIONS WITH INTELLIGENCE',
                'description': 'We build end-to-end AI systems that read, reason, and act — from invoice automation and document parsing to enterprise-grade workflows. Our solutions don’t just automate tasks — they make your business smarter, faster, and more scalable.',
                'primary': 'Explore Our Solutions',
                'secondary': 'Book a Free Consultation',
                'image': 'b2.png',
            },
            {
                'heading': 'Documents to Decisions - Fully Automated',
                'subtitle': 'POWERING THE NEXT GENERATION OF ACCOUNTS PAYABLE & DATA EXTRACTION',
                'description': 'Eliminate manual data entry and human bottlenecks. Our intelligent document processing combines OCR, LLMs, and workflow automation to extract, validate, and integrate data directly into your ERP or finance system — with precision and compliance.',
                'primary': 'See It in Action',
                'secondary': 'Talk to Our Experts',
                'image': 'b3.png',
            },
        ]
        for order, spec in enumerate(specs):
            HomeHeroSlide.objects.create(
                home=home,
                heading=spec['heading'],
                subtitle=spec['subtitle'],
                description=spec['description'],
                primary_cta_text=spec['primary'],
                primary_cta_url='/services/',
                secondary_cta_text=spec['secondary'],
                secondary_cta_url='/contact/',
                secondary_cta_background_color='#0b1730',
                secondary_cta_text_color='#67e8f9',
                image=f"home/slides/{spec['image']}",
                order=order,
                active=True,
            )

        response = self.client.get('/')

        self.assertContains(response, 'data-carousel-autoplay="true"')
        self.assertContains(response, 'data-carousel-interval="2000"')
        self.assertContains(response, 'data-carousel-direction="left"')
        content = response.content.decode()
        for spec in specs:
            for value in spec.values():
                self.assertIn(value.replace('&', '&amp;'), content)
        self.assertLess(
            content.index(specs[0]['heading']),
            content.index(specs[1]['heading']),
        )
        self.assertLess(
            content.index(specs[1]['heading']),
            content.index(specs[2]['heading']),
        )
        self.assertContains(response, 'Happy Clients', count=3)
        self.assertContains(response, 'Projects Completed', count=3)
        self.assertContains(response, 'Man Experience', count=3)
        self.assertEqual(
            HomeHeroSlide.objects.filter(home=home, active=True).count(),
            3,
        )

    def test_home_manager_can_draft_and_publish_statistic_cards(self):
        self.client.force_login(self.admin)
        home = HomePage.objects.create(hero_slider_statistics=[
            {'value': '50+', 'label': 'Happy Clients'},
        ])
        post_data = {
            'hero_heading': home.hero_heading,
            'hero_subtitle': home.hero_subtitle,
            'primary_cta_text': home.primary_cta_text,
            'primary_cta_url': home.primary_cta_url,
            'secondary_cta_text': home.secondary_cta_text,
            'secondary_cta_url': home.secondary_cta_url,
            'introduction': '',
            'featured_services': 'on',
            'featured_products': 'on',
            'featured_about': 'on',
            'featured_team': 'on',
            'hero_slider_autoplay': 'on',
            'hero_slider_interval': '2000',
            'hero_slider_transition_speed': '650',
            'hero_slider_direction': 'left',
            'hero_slider_statistics': (
                '75+ | Projects Completed\n'
                '120+ | Happy Clients\n'
                '100+ | Years of Experience'
            ),
        }

        response = self.client.post(
            reverse('dashboard_edit', args=['home', home.pk]),
            post_data,
        )

        self.assertEqual(response.status_code, 302)
        home.refresh_from_db()
        self.assertEqual(home.hero_slider_statistics, [
            {'value': '50+', 'label': 'Happy Clients'},
        ])
        draft = ManagedContentDraft.objects.get(module='home', object_id=str(home.pk))
        self.assertEqual(draft.payload['hero_slider_statistics'], [
            {'value': '75+', 'label': 'Projects Completed'},
            {'value': '120+', 'label': 'Happy Clients'},
            {'value': '100+', 'label': 'Years of Experience'},
        ])
        edit_response = self.client.get(reverse(
            'dashboard_managed_draft_edit',
            args=['home', draft.pk],
        ))
        self.assertContains(edit_response, '75+ | Projects Completed')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['home', draft.pk]))
        home.refresh_from_db()
        self.assertEqual(home.hero_slider_statistics, draft.payload['hero_slider_statistics'])

    def test_home_manager_rejects_malformed_statistic_cards(self):
        self.client.force_login(self.admin)
        home = HomePage.objects.create()
        post_data = {
            'hero_heading': home.hero_heading,
            'hero_subtitle': home.hero_subtitle,
            'primary_cta_text': home.primary_cta_text,
            'primary_cta_url': home.primary_cta_url,
            'secondary_cta_text': home.secondary_cta_text,
            'secondary_cta_url': home.secondary_cta_url,
            'introduction': '',
            'hero_slider_interval': '2000',
            'hero_slider_transition_speed': '650',
            'hero_slider_direction': 'left',
            'hero_slider_statistics': 'Missing separator',
        }

        response = self.client.post(
            reverse('dashboard_edit', args=['home', home.pk]),
            post_data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'must use the format')
        self.assertFalse(ManagedContentDraft.objects.filter(
            module='home',
            object_id=str(home.pk),
        ).exists())

    def test_media_library_shows_placements_and_assigns_images(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Media-managed service',
            short_description='Service summary',
            description='Service details',
            status='published',
        )
        product = Product.objects.create(
            name='Media-managed product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )
        home = HomePage.objects.create()
        slide = HomeHeroSlide.objects.create(
            home=home,
            heading='Media-managed slide',
            image='home/slides/original.jpg',
        )
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                asset = MediaAsset.objects.create(
                    file=SimpleUploadedFile('media-library.png', b'fake-image', content_type='image/png'),
                    name='Media library image',
                    uploaded_by=self.admin,
                )

                response = self.client.get(reverse('dashboard_list', args=['media']))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Media library image')
                self.assertContains(response, f'Service card image — {service.title}')
                self.assertContains(response, 'Homepage fallback background')
                self.assertContains(response, 'Homepage carousel slide — Media-managed slide')

                self.client.post(reverse('dashboard_list', args=['media']), {
                    'action': 'assign_asset',
                    'asset_id': asset.pk,
                    'target': f'service:{service.pk}:icon_image',
                })
                service.refresh_from_db()
                self.assertEqual(service.icon_image.name, asset.file.name)
                self.assertEqual(service.card_visual, 'icon')

                self.client.post(reverse('dashboard_list', args=['media']), {
                    'action': 'assign_asset',
                    'asset_id': asset.pk,
                    'target': f'product:{product.pk}:icon_image',
                })
                product.refresh_from_db()
                self.assertEqual(product.icon_image.name, asset.file.name)
                self.assertEqual(product.card_visual, 'icon')

                self.client.post(reverse('dashboard_list', args=['media']), {
                    'action': 'assign_asset',
                    'asset_id': asset.pk,
                    'target': f'home:{home.pk}:hero_background_image',
                })
                home.refresh_from_db()
                self.assertEqual(home.hero_background_image.name, asset.file.name)

                self.client.post(reverse('dashboard_list', args=['media']), {
                    'action': 'assign_asset',
                    'asset_id': asset.pk,
                    'target': f'home_slide:{slide.pk}:image',
                })
                slide.refresh_from_db()
                self.assertEqual(slide.image.name, asset.file.name)

                homepage = self.client.get('/')
                self.assertContains(homepage, 'class="home-carousel"')
                self.assertContains(homepage, 'class="product-showcase-card__icon"')
                self.assertContains(homepage, asset.file.url)

                library = self.client.get(reverse('dashboard_list', args=['media']))
                self.assertContains(library, 'Service card icon — Media-managed service')
                self.assertContains(library, 'Product card icon — Media-managed product')

    def test_media_delete_clears_references_and_removes_the_stored_file(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Delete-managed service',
            short_description='Service summary',
            description='Service details',
            status='published',
        )
        page = Page.objects.create(
            title='Image placement page',
            slug='image-placement-page',
            url_path='/image-placement-page/',
            status='published',
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                asset = MediaAsset.objects.create(
                    file=SimpleUploadedFile('delete-me.png', b'image-bytes', content_type='image/png'),
                    name='Delete me',
                    uploaded_by=self.admin,
                )
                file_name = asset.file.name
                file_path = Path(asset.file.path)
                service.icon_image = file_name
                service.save(update_fields=['icon_image'])

                section = PageSection.objects.create(
                    page=page,
                    section_type='image',
                    image=file_name,
                    config={'image_url': asset.file.url},
                    order=0,
                )
                page.draft_config = {'sections': [{'config': {'image_url': asset.file.url}}]}
                page.published_config = {'sections': [{'config': {'image_url': asset.file.url}}]}
                page.save(update_fields=['draft_config', 'published_config'])
                draft = ManagedContentDraft.objects.create(
                    module='services',
                    object_id=str(service.pk),
                    payload={'icon_image': file_name},
                    created_by=self.admin,
                    updated_by=self.admin,
                )
                managed_revision = ManagedContentRevision.objects.create(
                    draft=draft,
                    snapshot={'payload': {'icon_image': file_name}},
                    created_by=self.admin,
                )
                section_revision = SectionRevision.objects.create(
                    page=page,
                    snapshot={'sections': [{'config': {'image_url': asset.file.url}}]},
                    created_by=self.admin,
                )

                listing = self.client.get(reverse('dashboard_list', args=['media']))
                self.assertContains(listing, 'Delete file')
                self.assertTrue(file_path.is_file())
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(
                        reverse('dashboard_delete', args=['media', asset.pk]),
                    )

                self.assertRedirects(response, reverse('dashboard_list', args=['media']))
                self.assertFalse(MediaAsset.objects.filter(pk=asset.pk).exists())
                self.assertFalse(file_path.exists())
                service.refresh_from_db()
                self.assertFalse(service.icon_image)
                section.refresh_from_db()
                self.assertFalse(section.image)
                self.assertEqual(section.config['image_url'], '')
                page.refresh_from_db()
                self.assertEqual(
                    page.published_config['sections'][0]['config']['image_url'],
                    '',
                )
                draft.refresh_from_db()
                self.assertEqual(draft.payload['icon_image'], '')
                managed_revision.refresh_from_db()
                self.assertEqual(
                    managed_revision.snapshot['payload']['icon_image'],
                    '',
                )
                section_revision.refresh_from_db()
                self.assertEqual(
                    section_revision.snapshot['sections'][0]['config']['image_url'],
                    '',
                )

    def test_generic_search_uses_existing_text_fields(self):
        self.client.force_login(self.admin)
        HomePage.objects.create(hero_heading='Searchable company heading')
        response = self.client.get(reverse('dashboard_list', args=['home']), {'q': 'Searchable'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['objects']), 1)

    def test_manager_edit_stays_draft_until_explicit_publish(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Published service',
            slug='managed-service',
            short_description='Published summary',
            description='Published details',
            status='published',
        )

        edit_form = self.client.get(reverse('dashboard_edit', args=['services', service.pk]))
        self.assertContains(edit_form, 'data-icon-picker="true"')

        response = self.client.post(
            reverse('dashboard_edit', args=['services', service.pk]),
            self.service_form_data('Draft service'),
        )

        self.assertEqual(response.status_code, 302)
        service.refresh_from_db()
        self.assertEqual(service.title, 'Published service')
        draft = ManagedContentDraft.objects.get(module='services', object_id=str(service.pk))
        self.assertEqual(draft.state, 'draft')
        self.assertEqual(draft.payload['title'], 'Draft service')

        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['services', draft.pk],
        ))
        self.assertContains(preview, 'Draft service')
        self.assertContains(preview, 'noindex,nofollow')
        public_before_publish = self.client.get('/services/')
        self.assertContains(public_before_publish, 'Published service')
        self.assertNotContains(public_before_publish, 'Draft service')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service.refresh_from_db()
        self.assertEqual(service.title, 'Draft service')
        self.assertContains(self.client.get('/services/'), 'Draft service')

    def test_cloudinary_permission_error_is_shown_on_manager_form(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Published service',
            slug='cloudinary-permission-service',
            short_description='Published summary',
            description='Published details',
            status='published',
        )

        with patch(
            'company_website.dashboard.views._serialize_form',
            side_effect=NotAllowed('missing create permission'),
        ):
            response = self.client.post(
                reverse('dashboard_edit', args=['services', service.pk]),
                self.service_form_data('Updated service'),
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'does not have asset-create permission')
        self.assertFalse(
            ManagedContentDraft.objects.filter(
                module='services',
                object_id=str(service.pk),
            ).exists()
        )

    def test_published_service_icon_change_appears_on_service_detail(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Published service',
            slug='managed-service-icon',
            short_description='Published summary',
            description='Published details',
            icon='✦',
            status='published',
        )
        edit_url = reverse('dashboard_edit', args=['services', service.pk])
        data = self.service_form_data('Published service')
        data.update({
            'icon': 'Cloud',
            'technologies': '',
            'features': '[]',
            'benefits': '[]',
        })

        response = self.client.post(edit_url, data)
        self.assertEqual(response.status_code, 302)
        service.refresh_from_db()
        self.assertEqual(service.icon, '✦')

        draft = ManagedContentDraft.objects.get(
            module='services',
            object_id=str(service.pk),
        )
        self.client.post(
            reverse('dashboard_managed_draft_publish', args=['services', draft.pk])
        )
        service.refresh_from_db()
        self.assertEqual(service.icon, 'Cloud')
        self.assertContains(
            self.client.get(reverse('service_detail', args=[service.slug])),
            '<svg',
            html=False,
        )

    def test_service_technologies_accept_text_and_explain_accepted_formats(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Published service',
            slug='managed-service',
            short_description='Published summary',
            description='Published details',
            technologies=['Stored AI', 'Stored ML'],
            status='published',
        )
        edit_url = reverse('dashboard_edit', args=['services', service.pk])
        edit_form = self.client.get(edit_url)

        self.assertContains(edit_form, 'one item per line')
        self.assertEqual(
            edit_form.context['form']['technologies'].value(),
            'Stored AI\nStored ML',
        )

        data = self.service_form_data('Draft service')
        data.update({
            'technologies': 'Artificial Intelligence\nMachine Learning',
            'features': '["Feature one"]',
            'benefits': '[]',
        })
        response = self.client.post(edit_url, data)
        self.assertEqual(response.status_code, 302)
        draft = ManagedContentDraft.objects.get(
            module='services',
            object_id=str(service.pk),
        )
        draft_edit_url = reverse(
            'dashboard_managed_draft_edit',
            args=['services', draft.pk],
        )
        self.assertEqual(
            draft.payload['technologies'],
            ['Artificial Intelligence', 'Machine Learning'],
        )

        for technology_input, expected in (
            ('{"Artificial Intelligence (AI)", "Machine Learning (ML)"}',
             ['Artificial Intelligence (AI)', 'Machine Learning (ML)']),
            ('["Computer Vision", "OCR"]', ['Computer Vision', 'OCR']),
        ):
            data['technologies'] = technology_input
            response = self.client.post(draft_edit_url, data)
            self.assertEqual(response.status_code, 302)
            draft.refresh_from_db()
            self.assertEqual(draft.payload['technologies'], expected)

    def test_imported_service_list_wrappers_render_and_save_as_lists(self):
        self.client.force_login(self.admin)
        technologies = ['Python', 'Scikit-learn', 'OpenAI API']
        benefits = [
            {'title': 'Automation', 'description': 'Reduces repetitive work.'},
            {'title': 'Insights', 'description': 'Supports informed decisions.'},
        ]
        service = Service.objects.create(
            title='Imported service',
            slug='imported-service',
            short_description='Imported summary',
            description='Imported details',
            technologies={'technologies': technologies},
            benefits={'benefits': benefits},
            status='published',
        )
        edit_url = reverse('dashboard_edit', args=['services', service.pk])
        edit_form = self.client.get(edit_url)

        self.assertEqual(
            edit_form.context['form']['technologies'].value(),
            '\n'.join(technologies),
        )
        self.assertNotIn(
            '"benefits":',
            edit_form.context['form']['benefits'].value(),
        )

        data = self.service_form_data('Updated imported service')
        data.update({
            'technologies': '\n'.join(technologies),
            'features': '["Feature one"]',
            'benefits': edit_form.context['form']['benefits'].value(),
        })
        response = self.client.post(edit_url, data)

        self.assertEqual(response.status_code, 302)
        draft = ManagedContentDraft.objects.get(
            module='services',
            object_id=str(service.pk),
        )
        self.assertEqual(draft.payload['technologies'], technologies)
        self.assertEqual(draft.payload['benefits'], benefits)

    def test_new_service_card_is_not_public_until_published(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('dashboard_create', args=['services']),
            {
                'title': 'New public service',
                'slug': 'new-public-service',
                'short_description': 'New summary',
                'description': 'New details',
                'card_visual': 'cover',
                'order': '0',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Service.objects.filter(slug='new-public-service').exists())
        draft = ManagedContentDraft.objects.get(module='services', object_id='')
        self.assertContains(self.client.get('/services/'), 'No services are currently published.')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service = Service.objects.get(slug='new-public-service')
        self.assertEqual(service.status, 'published')
        self.assertContains(self.client.get('/services/'), 'New public service')

    def test_new_service_draft_can_be_discarded_from_edit_and_list_pages(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse('dashboard_create', args=['services']),
            {
                'title': 'Discarded draft service',
                'slug': 'discarded-draft-service',
                'short_description': 'Draft summary',
                'description': 'Draft details',
                'card_visual': 'cover',
                'order': '0',
            },
        )
        draft = ManagedContentDraft.objects.get(module='services', object_id='')
        edit_url = reverse('dashboard_managed_draft_edit', args=['services', draft.pk])

        self.assertContains(self.client.get(edit_url), 'Delete draft')
        self.assertContains(
            self.client.get(reverse('dashboard_list', args=['services'])),
            'Delete draft',
        )
        response = self.client.post(
            reverse('dashboard_managed_draft_delete', args=['services', draft.pk])
        )

        self.assertRedirects(response, reverse('dashboard_list', args=['services']))
        self.assertFalse(ManagedContentDraft.objects.filter(pk=draft.pk).exists())
        self.assertFalse(Service.objects.filter(slug='discarded-draft-service').exists())

    def test_about_edit_pages_offer_section_specific_delete_actions(self):
        self.client.force_login(self.admin)
        sections = (
            (AboutSection.objects.create(
                title='Company timeline',
                section_type='history',
                content='A company milestone.',
            ), 'Delete history item'),
            (AboutSection.objects.create(
                title='Testimonials',
                section_type='achievement',
                content='',
                data={'items': []},
            ), 'Delete testimonials'),
            (AboutSection.objects.create(
                title='Awards and achievements',
                section_type='achievement',
                content='Recognition details.',
            ), 'Delete achievement'),
        )
        for section, action_label in sections:
            response = self.client.get(
                reverse('dashboard_edit', args=['about', section.pk])
            )
            self.assertContains(response, action_label)

    def test_homepage_heading_is_private_until_published(self):
        self.client.force_login(self.admin)
        home = HomePage.objects.create(hero_heading='Published homepage heading')
        Product.objects.create(
            name='Homepage product',
            slug='homepage-product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )
        response = self.client.post(
            reverse('dashboard_edit', args=['home', home.pk]),
            {
                'hero_heading': 'Draft homepage heading',
                'hero_subtitle': 'Draft subtitle',
                'primary_cta_text': 'See services',
                'primary_cta_url': '/services/',
                'secondary_cta_text': 'Contact',
                'secondary_cta_url': '/contact/',
                'featured_services': 'on',
                'featured_products': 'on',
                'products_section_eyebrow': 'Draft product eyebrow',
                'products_section_heading': 'Draft product section heading',
                'products_section_description': 'Draft product section description.',
                'products_section_button_text': 'Browse products',
                'hero_slider_autoplay': 'on',
                'hero_slider_interval': '6000',
                'hero_slider_transition_speed': '650',
                'hero_slider_direction': 'left',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get('/'), 'Published homepage heading')
        self.assertNotContains(self.client.get('/'), 'Draft homepage heading')
        draft = ManagedContentDraft.objects.get(module='home', object_id=str(home.pk))
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['home', draft.pk],
        ))
        self.assertContains(preview, 'Draft homepage heading')
        self.assertContains(preview, 'Draft product section heading')
        self.assertContains(preview, 'Homepage product')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['home', draft.pk]))
        published_home = self.client.get('/')
        self.assertContains(published_home, 'Draft homepage heading')
        self.assertContains(published_home, 'Draft product section heading')

    def test_site_page_content_draft_previews_and_publishes_products_and_services(self):
        self.client.force_login(self.admin)
        site = SiteSettings.objects.create(
            company_name='Published settings',
            logo='brand/published-logo.png',
            company_name_image='brand/published-wordmark.webp',
        )
        Product.objects.create(
            name='Preview product',
            slug='preview-product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )
        Service.objects.create(
            title='Preview service',
            slug='preview-service',
            short_description='Service summary',
            description='Service details',
            status='published',
        )
        AboutSection.objects.create(
            title='Discovery step',
            section_type='process',
            content='We learn the requirements.',
            active=True,
        )
        data = {
            'company_name': 'Draft settings',
            'tagline': 'Draft company tagline',
            'logo_alt_text': 'Draft company logo',
            'company_name_image_alt_text': 'Draft company wordmark',
            'logo_width': '176',
            'logo_height': '48',
            'logo_max_width': '300',
            'logo_tablet_width': '144',
            'logo_tablet_height': '40',
            'logo_mobile_width': '118',
            'logo_mobile_height': '34',
            'logo_alignment': 'center',
            'logo_vertical_alignment': 'top',
            'logo_fit': 'contain',
            'logo_display_mode': 'image_and_name',
            'logo_spacing': '18',
            'logo_header_background': 'light',
            'header_padding': '12',
            'home_cta_visible': 'on',
            'product_page_hero_visible': 'on',
            'product_page_heading': 'Draft Products Heading',
            'product_page_description': 'Draft Products Description',
            'product_cta_visible': 'on',
            'product_cta_heading': 'Draft Product CTA',
            'product_cta_button_text': 'Contact Product Team',
            'product_cta_button_url': '/contact/?source=products',
            'services_page_hero_visible': 'on',
            'services_page_heading': 'Draft Services Heading',
            'services_page_description': 'Draft Services Description',
            'services_process_visible': 'on',
            'services_process_heading': 'Draft Process Heading',
            'services_process_description': 'Draft Process Description',
            'about_page_hero_visible': 'on',
            'about_page_heading': 'Draft About Heading',
            'about_page_description': 'Draft About Description',
            'about_trust_section_visible': 'on',
            'about_partner_heading': 'Draft About Partner',
            'about_highlights': '[{"icon":"✦","title":"Draft highlight","description":"Draft highlight description."}]',
            'site_icon_arrow_right': '✧',
            'about_highlight_icon_0': '☼',
            'site_icon_process_one': '🚀',
            'about_page_cta_visible': 'on',
            'about_page_cta_text': 'Draft About Button',
            'about_page_cta_url': '/about/#about-details',
            'team_page_hero_visible': 'on',
            'team_page_heading': 'Draft Team Heading',
            'team_page_description': 'Draft Team Description',
            'team_page_cta_text': 'Meet our people',
            'team_page_cta_url': '/team/#team-members',
            'team_section_visible': 'on',
            'team_section_heading': 'Draft Team Cards Heading',
            'team_section_button_text': 'See all people',
        }

        edit_form = self.client.get(reverse('dashboard_edit', args=['settings', site.pk]))
        self.assertContains(edit_form, 'data-icon-picker="true"')
        self.assertContains(edit_form, 'Branding &amp; Logo Settings')
        self.assertContains(edit_form, 'data-branding-preview')
        self.assertContains(edit_form, 'data-branding-device="mobile"')
        self.assertContains(edit_form, 'name="logo-clear"')
        self.assertContains(edit_form, 'Company name image (replaces name text)')
        self.assertContains(edit_form, 'name="company_name_image-clear"')
        self.assertContains(edit_form, 'data-branding-preview-name-image')

        response = self.client.post(
            reverse('dashboard_edit', args=['settings', site.pk]),
            data,
        )

        self.assertEqual(response.status_code, 302)
        site.refresh_from_db()
        self.assertEqual(site.product_page_heading, '')
        draft = ManagedContentDraft.objects.get(module='settings', object_id=str(site.pk))
        self.assertEqual(draft.payload['icon_overrides']['arrow_right'], '✧')
        self.assertEqual(draft.payload['icon_overrides']['process_one'], '🚀')
        self.assertEqual(draft.payload['about_highlights'][0]['icon'], '☼')
        self.assertEqual(draft.payload['logo_alignment'], 'center')
        self.assertEqual(draft.payload['logo_tablet_width'], 144)
        self.assertEqual(draft.payload['logo_alt_text'], 'Draft company logo')
        self.assertEqual(draft.payload['company_name_image_alt_text'], 'Draft company wordmark')
        edit_response = self.client.get(reverse(
            'dashboard_managed_draft_edit',
            args=['settings', draft.pk],
        ))
        self.assertContains(edit_response, 'Preview Products')
        self.assertContains(edit_response, 'Preview changes')
        self.assertContains(edit_response, 'Publish changes')
        self.assertContains(edit_response, 'Preview Services')
        self.assertContains(edit_response, 'Preview About')
        self.assertContains(edit_response, 'Preview Team')
        self.assertNotContains(edit_response, 'Preview Contact')

        products_preview = self.client.get(
            reverse('dashboard_managed_draft_preview', args=['settings', draft.pk]),
            {'preview_page': 'products'},
        )
        product_preview = self.client.get(
            reverse('dashboard_managed_draft_preview', args=['settings', draft.pk]),
            {'preview_page': 'product-detail'},
        )
        services_preview = self.client.get(
            reverse('dashboard_managed_draft_preview', args=['settings', draft.pk]),
            {'preview_page': 'services'},
        )
        about_preview = self.client.get(
            reverse('dashboard_managed_draft_preview', args=['settings', draft.pk]),
            {'preview_page': 'about'},
        )
        team_preview = self.client.get(
            reverse('dashboard_managed_draft_preview', args=['settings', draft.pk]),
            {'preview_page': 'team'},
        )
        self.assertContains(products_preview, 'Draft Products Heading')
        self.assertContains(products_preview, 'Draft Product CTA')
        self.assertContains(product_preview, 'Draft Product CTA')
        self.assertContains(product_preview, 'Contact Product Team')
        self.assertContains(services_preview, 'Draft Services Heading')
        self.assertContains(services_preview, 'Draft Process Heading')
        self.assertContains(services_preview, 'Discovery step')
        self.assertContains(about_preview, 'Draft About Heading')
        self.assertContains(about_preview, 'Draft About Partner')
        self.assertContains(about_preview, 'Draft highlight')
        self.assertContains(about_preview, 'data-logo-alignment="center"')
        self.assertContains(about_preview, 'Draft company logo')
        self.assertContains(about_preview, 'Draft company tagline')
        self.assertContains(team_preview, 'Draft Team Heading')
        self.assertContains(team_preview, 'Draft Team Cards Heading')
        self.assertNotContains(self.client.get('/products/'), 'Draft Products Heading')
        self.assertNotContains(self.client.get('/about/'), 'Draft About Heading')
        self.assertNotContains(self.client.get('/team/'), 'Draft Team Heading')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['settings', draft.pk]))
        site.refresh_from_db()
        self.assertEqual(site.product_page_heading, 'Draft Products Heading')
        self.assertContains(self.client.get('/products/'), 'Draft Products Heading')
        self.assertContains(self.client.get('/services/'), 'Draft Services Heading')
        self.assertContains(self.client.get('/about/'), 'Draft About Heading')
        self.assertContains(self.client.get('/team/'), 'Draft Team Heading')

    def test_process_section_draft_previews_on_the_services_page(self):
        self.client.force_login(self.admin)
        step = AboutSection.objects.create(
            title='Published discovery step',
            section_type='process',
            content='Original process copy.',
            order=0,
            active=True,
        )

        edit_form = self.client.get(reverse('dashboard_edit', args=['about', step.pk]))
        self.assertContains(edit_form, 'Process step icon')
        self.assertContains(edit_form, 'data-icon-picker="true"')

        response = self.client.post(
            reverse('dashboard_edit', args=['about', step.pk]),
            {
                'title': 'Draft discovery step',
                'section_type': 'process',
                'content': 'Draft process copy.',
                'data': '{}',
                'icon_picker': '🧠',
                'order': '0',
            },
        )

        self.assertEqual(response.status_code, 302)
        draft = ManagedContentDraft.objects.get(module='about', object_id=str(step.pk))
        self.assertEqual(draft.payload['data']['icon'], '🧠')
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['about', draft.pk],
        ))
        self.assertContains(preview, 'Draft discovery step')
        self.assertContains(preview, 'Draft process copy.')
        self.assertContains(preview, 'class="services-catalog"')

    def test_about_manager_adds_highlights_as_drafts_before_publishing(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('dashboard_create', args=['about']),
            {
                'title': 'Editable AI highlight',
                'section_type': 'why_choose',
                'content': 'This copy is managed through About Manager.',
                'data': '{"icon":"◎"}',
                'order': '0',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(AboutSection.objects.filter(title='Editable AI highlight').exists())
        draft = ManagedContentDraft.objects.get(module='about', object_id='')
        self.assertNotContains(self.client.get('/about/'), 'Editable AI highlight')
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['about', draft.pk],
        ))
        self.assertContains(preview, 'Editable AI highlight')
        self.assertContains(preview, 'This copy is managed through About Manager.')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['about', draft.pk]))
        self.assertContains(self.client.get('/about/'), 'Editable AI highlight')

    def test_team_manager_adds_profiles_as_drafts_before_publishing(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('dashboard_create', args=['team']),
            {
                'name': 'Editable team profile',
                'designation': 'AI Engineer',
                'department': 'Engineering',
                'biography': 'Profile copy managed through Team Manager.',
                'skills': '["AI", "Python"]',
                'linkedin_url': 'https://www.linkedin.com/in/example',
                'github_url': '',
                'email': 'profile@example.test',
                'order': '0',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(TeamMember.objects.filter(name='Editable team profile').exists())
        draft = ManagedContentDraft.objects.get(module='team', object_id='')
        self.assertNotContains(self.client.get('/team/'), 'Editable team profile')
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['team', draft.pk],
        ))
        self.assertContains(preview, 'Editable team profile')
        self.assertContains(preview, 'Profile copy managed through Team Manager.')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['team', draft.pk]))
        self.assertContains(self.client.get('/team/'), 'Editable team profile')

    def test_about_manager_edits_and_stages_removal_until_published(self):
        self.client.force_login(self.admin)
        section = AboutSection.objects.create(
            title='Published About highlight',
            section_type='why_choose',
            content='Published copy.',
            data={'icon': '✦'},
        )

        self.client.post(
            reverse('dashboard_edit', args=['about', section.pk]),
            {
                'title': 'Updated About highlight',
                'section_type': 'why_choose',
                'content': 'Updated copy.',
                'data': '{"icon":"◎"}',
                'icon_picker': '☼',
                'order': '0',
            },
        )
        draft = ManagedContentDraft.objects.get(module='about', object_id=str(section.pk))
        self.assertEqual(draft.payload['data']['icon'], '☼')
        self.assertContains(self.client.get('/about/'), 'Published About highlight')
        self.assertNotContains(self.client.get('/about/'), 'Updated About highlight')
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['about', draft.pk],
        ))
        self.assertContains(preview, 'Updated About highlight')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['about', draft.pk]))
        self.assertContains(self.client.get('/about/'), 'Updated About highlight')
        self.client.post(reverse('dashboard_delete', args=['about', section.pk]))
        self.assertContains(self.client.get('/about/'), 'Updated About highlight')

        draft.refresh_from_db()
        self.assertTrue(draft.is_deleted)
        self.client.post(reverse('dashboard_managed_draft_publish', args=['about', draft.pk]))
        self.assertNotContains(self.client.get('/about/'), 'Updated About highlight')

    def test_team_manager_edits_and_stages_removal_until_published(self):
        self.client.force_login(self.admin)
        member = TeamMember.objects.create(
            name='Published teammate',
            designation='Engineer',
            biography='Published profile.',
        )

        self.client.post(
            reverse('dashboard_edit', args=['team', member.pk]),
            {
                'name': 'Updated teammate',
                'designation': 'AI Engineer',
                'department': 'Engineering',
                'biography': 'Updated profile.',
                'skills': '[]',
                'linkedin_url': '',
                'github_url': '',
                'email': '',
                'order': '0',
            },
        )
        draft = ManagedContentDraft.objects.get(module='team', object_id=str(member.pk))
        self.assertContains(self.client.get('/team/'), 'Published teammate')
        self.assertNotContains(self.client.get('/team/'), 'Updated teammate')
        preview = self.client.get(reverse(
            'dashboard_managed_draft_preview',
            args=['team', draft.pk],
        ))
        self.assertContains(preview, 'Updated teammate')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['team', draft.pk]))
        self.assertContains(self.client.get('/team/'), 'Updated teammate')
        self.client.post(reverse('dashboard_delete', args=['team', member.pk]))
        self.assertContains(self.client.get('/team/'), 'Updated teammate')

        draft.refresh_from_db()
        self.assertTrue(draft.is_deleted)
        self.client.post(reverse('dashboard_managed_draft_publish', args=['team', draft.pk]))
        self.assertNotContains(self.client.get('/team/'), 'Updated teammate')

    def test_team_manager_updates_image_focal_point_without_reuploading(self):
        self.client.force_login(self.admin)
        member = TeamMember.objects.create(
            name='Existing portrait',
            designation='Engineer',
            profile_image='team/existing-portrait.png',
        )
        edit_form = self.client.get(reverse('dashboard_edit', args=['team', member.pk]))
        self.assertContains(edit_form, 'data-image-preview')
        self.assertContains(edit_form, 'data-display-profile="team"')
        self.assertContains(edit_form, 'id="id_image_position_y"')

        response = self.client.post(
            reverse('dashboard_edit', args=['team', member.pk]),
            {
                'name': member.name,
                'designation': member.designation,
                'department': '',
                'biography': '',
                'skills': '[]',
                'linkedin_url': '',
                'github_url': '',
                'email': '',
                'order': '0',
                'image_position_y': '8',
            },
        )

        self.assertEqual(response.status_code, 302)
        draft = ManagedContentDraft.objects.get(module='team', object_id=str(member.pk))
        self.assertEqual(draft.payload['profile_image'], 'team/existing-portrait.png')
        self.assertEqual(draft.payload['image_position_y'], 8)

        response = self.client.post(
            reverse('dashboard_managed_draft_publish', args=['team', draft.pk]),
        )

        self.assertEqual(response.status_code, 302)
        member.refresh_from_db()
        self.assertEqual(member.profile_image.name, 'team/existing-portrait.png')
        self.assertEqual(member.image_position_y, 8)

    def test_manager_can_select_an_existing_library_image(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Image-ready service',
            slug='image-ready-service',
            short_description='Summary',
            description='Details',
            status='published',
        )
        asset = MediaAsset.objects.create(
            file=SimpleUploadedFile('library-image.png', b'image-bytes', content_type='image/png'),
            name='Library image',
            uploaded_by=self.admin,
        )
        response = self.client.get(reverse('dashboard_media_picker_api'), {'q': 'Library'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['results'][0]['id'], asset.pk)

        self.client.post(
            reverse('dashboard_edit', args=['services', service.pk]),
            {
                **self.service_form_data('Image-ready service'),
                'media_asset_cover_image': str(asset.pk),
            },
        )
        draft = ManagedContentDraft.objects.get(module='services', object_id=str(service.pk))
        self.assertEqual(draft.payload['cover_image'], asset.file.name)
        service.refresh_from_db()
        self.assertFalse(service.cover_image)

        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service.refresh_from_db()
        self.assertEqual(service.cover_image.name, asset.file.name)

    def test_revision_restore_remains_unpublished_until_published(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Original service',
            slug='managed-service',
            short_description='Original summary',
            description='Original details',
            status='published',
        )
        self.client.post(
            reverse('dashboard_edit', args=['services', service.pk]),
            self.service_form_data('Revised service'),
        )
        draft = ManagedContentDraft.objects.get(module='services', object_id=str(service.pk))
        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service.refresh_from_db()
        self.assertEqual(service.title, 'Revised service')

        original_revision = draft.revisions.filter(
            snapshot__payload__title='Original service',
        ).first()
        self.assertIsNotNone(original_revision)
        self.client.post(reverse(
            'dashboard_managed_draft_restore',
            args=['services', draft.pk, original_revision.pk],
        ))

        service.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(service.title, 'Revised service')
        self.assertEqual(draft.payload['title'], 'Original service')
        self.assertEqual(draft.state, 'draft')
        self.assertContains(self.client.get('/services/'), 'Revised service')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service.refresh_from_db()
        self.assertEqual(service.title, 'Original service')

    def test_removal_of_published_content_is_staged(self):
        self.client.force_login(self.admin)
        service = Service.objects.create(
            title='Keep until approved',
            slug='keep-until-approved',
            short_description='Summary',
            description='Details',
            status='published',
        )

        self.client.post(reverse('dashboard_delete', args=['services', service.pk]))

        service.refresh_from_db()
        draft = ManagedContentDraft.objects.get(module='services', object_id=str(service.pk))
        self.assertEqual(service.status, 'published')
        self.assertTrue(draft.is_deleted)
        self.assertContains(self.client.get('/services/'), 'Keep until approved')

        self.client.post(reverse('dashboard_managed_draft_publish', args=['services', draft.pk]))
        service.refresh_from_db()
        self.assertEqual(service.status, 'draft')
        self.assertNotContains(self.client.get('/services/'), 'Keep until approved')

    def test_publish_accepts_a_recently_published_draft_and_stale_draft_is_friendly(self):
        self.client.force_login(self.admin)
        home = HomePage.objects.create()
        slide = HomeHeroSlide.objects.create(
            home=home,
            heading='Original slide',
            image='home/slides/original.jpg',
            active=True,
        )
        edit_url = reverse('dashboard_edit', args=['home_slides', slide.pk])
        self.client.post(edit_url, {
            'home': str(home.pk),
            'heading': 'Published slide',
            'subtitle': '',
            'description': '',
            'image': '',
            'primary_cta_text': 'Explore',
            'primary_cta_url': '/services/',
            'secondary_cta_text': '',
            'secondary_cta_url': '',
            'secondary_cta_background_color': '#f8fafc',
            'secondary_cta_text_color': '#0f172a',
            'order': '0',
        })
        draft = ManagedContentDraft.objects.get(module='home_slides', object_id=str(slide.pk))
        self.assertEqual(draft.payload['secondary_cta_background_color'], '#f8fafc')
        self.assertEqual(draft.payload['secondary_cta_text_color'], '#0f172a')

        publish_url = reverse(
            'dashboard_managed_draft_publish',
            args=['home_slides', draft.pk],
        )
        self.client.post(publish_url)
        draft.refresh_from_db()
        slide.refresh_from_db()
        self.assertEqual(draft.state, 'published')
        self.assertEqual(slide.heading, 'Published slide')
        self.assertEqual(slide.secondary_cta_background_color, '#f8fafc')
        self.assertEqual(slide.secondary_cta_text_color, '#0f172a')

        response = self.client.post(publish_url)
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertEqual(draft.state, 'published')

        stale_url = reverse(
            'dashboard_managed_draft_publish',
            args=['home_slides', '00000000-0000-0000-0000-000000000000'],
        )
        response = self.client.post(stale_url)
        self.assertRedirects(response, reverse('dashboard_list', args=['home_slides']))

    def test_deployment_trigger_without_configuration_records_failure(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('deployment_trigger'), {'branch': 'main', 'workflow': 'deploy.yml'})
        self.assertEqual(response.status_code, 302)
        record = DeploymentRecord.objects.latest('started_at')
        self.assertEqual(record.status, 'failed')


class DemoContentCommandTests(TestCase):
    @override_settings(
        CMS_ADMIN_USERNAME='demo-admin',
        CMS_ADMIN_PASSWORD='StrongPass!123',
    )
    def test_dry_run_repeat_run_and_force_update_are_safe(self):
        CustomUser.objects.create_superuser(
            username='demo-admin',
            email='demo-admin@example.test',
            password='StrongPass!123',
        )
        original_theme = ThemeSettings.objects.create(
            primary_color='#123456',
            secondary_color='#0f172a',
            accent_color='#38bdf8',
            background_color='#ffffff',
            text_color='#172033',
            font_family='system-ui, sans-serif',
            button_radius=8,
            active=True,
        )
        collision = Service.objects.create(
            slug=SERVICES[0]['slug'],
            title='Existing editorial service',
            short_description='User-managed content.',
        )
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                output = StringIO()
                call_command('seed_demo_content', '--dry-run', stdout=output)
                self.assertIn('would_created=8', output.getvalue())
                self.assertEqual(Article.objects.count(), 0)
                self.assertEqual(MediaAsset.objects.count(), 0)
                self.assertEqual(DemoContentRecord.objects.count(), 0)
                self.assertEqual(list(Path(media_root).rglob('*')), [])

                call_command('seed_demo_content', stdout=StringIO())
                self.assertEqual(Article.objects.count(), 8)
                self.assertEqual(Service.objects.count(), 8)
                self.assertEqual(MediaAsset.objects.count(), 26)
                self.assertEqual(collision.title, 'Existing editorial service')
                self.assertFalse(DemoContentRecord.objects.filter(
                    seed_key=f"service:{SERVICES[0]['slug']}"
                ).exists())

                illustration = MediaAsset.objects.get(
                    name='Demo illustration - AI and software solutions'
                )
                self.assertEqual(illustration.file_type, 'image/svg+xml')
                self.assertTrue(Path(media_root, illustration.file.name).is_file())

                managed_service = Service.objects.get(slug=SERVICES[1]['slug'])
                managed_service.title = 'Local editorial update'
                managed_service.save()
                call_command('seed_demo_content', stdout=StringIO())
                managed_service.refresh_from_db()
                self.assertEqual(managed_service.title, 'Local editorial update')
                self.assertEqual(Article.objects.count(), 8)

                call_command('seed_demo_content', '--force-demo-update', stdout=StringIO())
                managed_service.refresh_from_db()
                collision.refresh_from_db()
                original_theme.refresh_from_db()
                self.assertEqual(managed_service.title, SERVICES[1]['title'])
                self.assertEqual(collision.title, 'Existing editorial service')
                self.assertEqual(original_theme.primary_color, '#123456')
                self.assertEqual(ThemeSettings.objects.count(), 1)


@override_settings(
    CMS_ADMIN_USERNAME='backup-admin',
    CMS_ADMIN_PASSWORD='StrongPass!123',
)
class CmsBackupMergeCommandTests(TestCase):
    @staticmethod
    def backup_data():
        return {
            'branding': {
                'logoText': 'Backup tagline',
                'companyName': 'Backup company',
                'logoUrl': '',
                'companyNameImageUrl': '',
                'faviconUrl': '',
                'footerLogoUrl': '',
                'footerCompanyNameImageUrl': '',
            },
            'hero': {
                'title': 'Backup hero',
                'subtitle': 'Backup subtitle',
                'description': 'Backup description',
                'stats': [],
                'slides': [{
                    'title': 'Backup hero',
                    'subtitle': 'Backup subtitle',
                    'description': 'Backup description',
                    'cta1': 'Services',
                    'cta2': 'Contact',
                    'imageUrl': '',
                }],
            },
            'services': {
                'title': 'Services',
                'subtitle': '',
                'description': '',
                'items': [{
                    'title': 'Imported service',
                    'description': 'Imported service description',
                    'icon': 'code',
                    'imageUrl': '',
                    'features': [],
                }],
            },
            'projects': {
                'title': 'Projects',
                'subtitle': '',
                'description': '',
                'items': [{
                    'id': 'project-1',
                    'title': 'Imported project',
                    'description': 'Imported project description',
                    'imageUrl': '',
                    'tags': [],
                }],
            },
            'contact': {
                'phone': '1234567890',
                'email': 'backup@example.test',
                'address': 'Backup address',
            },
            'testimonials': [],
            'timeline': [],
            'team': {
                'title': 'Team',
                'subtitle': '',
                'description': '',
                'members': [{
                    'name': 'Backup member',
                    'position': 'Engineer',
                    'bio': 'Backup biography',
                    'imageUrl': '',
                    'linkedin': '',
                    'email': 'member@example.test',
                }],
            },
            'clients': [],
            'cloudPartners': [],
        }

    def test_merge_updates_matching_rows_preserves_other_content_and_is_repeatable(self):
        admin = CustomUser.objects.create_superuser(
            username='backup-admin',
            email='backup-admin@example.test',
            password='StrongPass!123',
        )
        existing_home = HomePage.objects.create(hero_heading='Old hero')
        SiteSettings.objects.create(
            company_name='Old company',
            contact_page_heading='Keep this setting',
        )
        existing_service = Service.objects.create(
            title='Old service',
            slug='imported-service',
            short_description='Old description',
        )
        Service.objects.create(
            title='Keep service',
            slug='keep-service',
            short_description='Unrelated service',
        )
        TeamMember.objects.create(name='Backup member', designation='Engineer')
        AboutSection.objects.create(
            title='Keep section',
            section_type='mission',
            content='Unrelated section',
        )
        NavigationItem.objects.create(label='Old services', url='/services/')
        NavigationItem.objects.create(label='Keep link', url='/custom/')
        services_nav_count = NavigationItem.objects.filter(url='/services/').count()

        with tempfile.TemporaryDirectory() as temp_dir:
            backup_path = Path(temp_dir) / 'backup.json'
            backup_path.write_text(json.dumps(self.backup_data()), encoding='utf-8')
            call_command(
                'replace_cms_backup',
                str(backup_path),
                '--merge',
                stdout=StringIO(),
            )
            call_command(
                'replace_cms_backup',
                str(backup_path),
                '--merge',
                stdout=StringIO(),
            )

        existing_home.refresh_from_db()
        existing_service.refresh_from_db()
        site_settings = SiteSettings.objects.get()
        self.assertEqual(existing_home.hero_heading, 'Backup hero')
        self.assertEqual(existing_service.title, 'Imported service')
        self.assertEqual(Service.objects.count(), 2)
        self.assertEqual(TeamMember.objects.count(), 1)
        self.assertEqual(TeamMember.objects.get().biography, 'Backup biography')
        self.assertEqual(site_settings.company_name, 'Backup company')
        self.assertEqual(site_settings.contact_page_heading, 'Keep this setting')
        self.assertTrue(AboutSection.objects.filter(title='Keep section').exists())
        self.assertEqual(AboutSection.objects.filter(title='Backup hero').count(), 1)
        services_navigation = NavigationItem.objects.filter(url='/services/')
        self.assertEqual(services_navigation.count(), services_nav_count)
        self.assertFalse(services_navigation.exclude(label='Services').exists())
        self.assertTrue(NavigationItem.objects.filter(url='/custom/').exists())
        self.assertEqual(Page.objects.filter(slug='source-content-backup').count(), 1)
        self.assertEqual(Page.objects.filter(slug='contact').count(), 1)
        self.assertEqual(PageSection.objects.filter(section_type='contact').count(), 1)
        self.assertTrue(CustomUser.objects.filter(pk=admin.pk).exists())
