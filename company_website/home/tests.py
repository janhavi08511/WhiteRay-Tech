import tempfile
from io import BytesIO
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from PIL import Image

from company_website.page_builder.models import Page, PageSection
from company_website.accounts.models import CustomUser
from company_website.about.models import AboutSection
from company_website.content.models import Article
from company_website.home.models import ClientPartner, HomeHeroSlide, HomePage
from company_website.products.models import Product
from company_website.site_settings.models import (
    AnimatedSiteIcon,
    ContactInquiry,
    SiteSettings,
)
from company_website.services.models import Service
from company_website.team.models import TeamMember


class ImportedBackupRenderingTests(TestCase):
    def setUp(self):
        SiteSettings.objects.create(company_name='Imported company')
        source_content = {
            'hero': {
                'title': 'Original backup hero title',
                'subtitle': 'Original backup subtitle',
                'description': 'Original backup description',
                'stats': [],
                'slides': [{
                    'title': 'Slide title',
                    'subtitle': 'Slide subtitle',
                    'description': 'Slide description',
                    'cta1': 'Services',
                    'cta2': 'Contact',
                }],
            },
            'services': {
                'title': 'Original services heading',
                'subtitle': 'Service subtitle',
                'description': 'Service description',
            },
            'projects': {
                'title': 'Original projects heading',
                'subtitle': 'Project subtitle',
                'description': 'Project description',
            },
            'team': {
                'title': 'Original team heading',
                'subtitle': 'Team subtitle',
                'description': 'Team description',
            },
            'testimonials': [],
            'clients': [],
            'cloudPartners': [],
            'contact': {
                'address': 'Original contact address',
                'email': 'contact@example.test',
                'phone': '555-0100',
            },
        }
        Page.objects.create(
            title='Imported source content',
            slug='source-content-backup',
            url_path='/source-content/',
            status='draft',
            published_config={'source_backup': source_content},
        )

    def test_homepage_renders_the_stored_backup_content(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Original backup hero title')
        self.assertContains(response, 'Original services heading')
        self.assertContains(response, 'class="home-services"')
        self.assertContains(response, 'class="services-page-hero"')
        self.assertContains(response, 'Original projects heading')
        self.assertContains(response, 'home-product-showcase')
        self.assertContains(response, 'Original team heading')
        self.assertNotContains(response, 'Fictional demo profiles')

    def test_draft_backup_archive_is_not_public(self):
        response = self.client.get('/source-content/')

        self.assertEqual(response.status_code, 404)


class HomePageContentRenderingTests(TestCase):
    def test_homepage_renders_contact_information_and_form_after_closing_cta(self):
        SiteSettings.objects.create(
            contact_email='hello@example.test',
            phone_number='+1-555-0100',
            office_address='Nashik, Maharashtra',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'contact-info-card')
        self.assertContains(response, 'contact-form-card')
        self.assertContains(response, 'hello@example.test')
        self.assertContains(response, '+1-555-0100')
        self.assertContains(response, 'Nashik, Maharashtra')
        self.assertContains(response, 'name="contact_form" value="1"')
        content = response.content.decode()
        self.assertLess(
            content.index('Let’s build something intelligent together.'),
            content.index('contact-info-card'),
        )

    def test_homepage_contact_form_saves_inquiry_and_shows_confirmation(self):
        self.client.get('/')
        captcha_answer = self.client.session['contact_captcha_answer']

        response = self.client.post('/', {
            'contact_form': '1',
            'name': 'Taylor Example',
            'email': 'taylor@example.test',
            'phone': '',
            'company': 'Example Co',
            'service_interest': 'AI Consultancy',
            'message': 'We would like to discuss a demo.',
            'captcha_answer': captcha_answer,
            'consent': 'on',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/?submitted=1#home-contact')
        self.assertEqual(ContactInquiry.objects.count(), 1)

        confirmation = self.client.get(response.url)
        self.assertEqual(confirmation.status_code, 200)
        self.assertContains(
            confirmation,
            'Your inquiry was saved for follow-up. No email was sent.',
        )

    def test_homepage_contact_form_rejects_incorrect_captcha(self):
        self.client.get('/')
        response = self.client.post('/', {
            'contact_form': '1',
            'name': 'Taylor Example',
            'email': 'taylor@example.test',
            'service_interest': 'AI Consultancy',
            'message': 'Please contact me.',
            'captcha_answer': '0',
            'consent': 'on',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactInquiry.objects.count(), 0)
        self.assertContains(response, 'The verification answer is incorrect.')

    def test_homepage_section_navigation_keeps_standalone_pages_available(self):
        Service.objects.create(
            title='Homepage anchor service',
            short_description='Service summary',
            description='Service details',
            status='published',
        )
        Product.objects.create(
            name='Homepage anchor product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )
        contact_page = Page.objects.create(
            title='Contact Us',
            slug='contact',
            url_path='/contact/',
            page_type='contact',
            status='published',
        )
        PageSection.objects.create(
            page=contact_page,
            section_type='contact',
            heading='Start a conversation',
            order=0,
        )
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-home-page="true"')
        for section_id in ('top', 'services', 'products', 'about', 'team', 'contact'):
            self.assertContains(response, f'id="{section_id}"')
            self.assertContains(response, f'data-home-section="{section_id}"')

        for path in ('/services/', '/products/', '/about/', '/team/', '/contact/'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_homepage_about_section_uses_about_us_eyebrow(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ABOUT US')
        self.assertContains(response, 'Trusted AI Partner')

    def test_homepage_process_matches_reference_and_uses_editable_steps(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'process-showcase')
        self.assertContains(response, 'OUR PROCESS')
        self.assertContains(response, 'Proven Development Process')
        self.assertContains(response, 'Understanding your business objectives')
        self.assertContains(response, 'Crafting the perfect solution architecture')
        self.assertContains(response, 'Building with cutting-edge technologies')
        self.assertContains(response, 'Rigorous testing and quality assurance')
        self.assertContains(response, 'Launching and supporting your success')
        self.assertEqual(response.content.count(b'class="process-showcase__card"'), 5)

    def test_admin_can_upload_local_animated_flaticon_icon_for_homepage_about(self):
        admin = CustomUser.objects.create_superuser(
            username='animated-icon-admin',
            password='StrongPass!123',
        )
        self.client.force_login(admin)
        output = BytesIO()
        first_frame = Image.new('RGB', (2, 2), 'red')
        second_frame = Image.new('RGB', (2, 2), 'blue')
        first_frame.save(
            output,
            format='GIF',
            save_all=True,
            append_images=[second_frame],
            duration=100,
            loop=0,
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(
                MEDIA_ROOT=media_root,
                CMS_ADMIN_USERNAME='animated-icon-admin',
                CMS_ADMIN_PASSWORD='StrongPass!123',
            ):
                create_form = self.client.get('/admin/cms/animated_icons/create/')
                self.assertEqual(create_form.status_code, 200)
                self.assertContains(create_form, 'Flaticon animated icons')
                response = self.client.post(
                    '/admin/cms/animated_icons/create/',
                    {
                        'placement': 'home_about',
                        'file': SimpleUploadedFile(
                            'about-us.gif',
                            output.getvalue(),
                            content_type='image/gif',
                        ),
                        'attribution_text': 'Animated icon by Example Creator via Flaticon',
                        'attribution_url': 'https://www.flaticon.com/authors/example-creator',
                        'active': 'on',
                    },
                )

                self.assertEqual(response.status_code, 302)
                icon = AnimatedSiteIcon.objects.get(placement='home_about')
                self.assertTrue(Path(icon.file.path).is_file())
                homepage = self.client.get('/')
                self.assertContains(homepage, 'ABOUT US')
                self.assertContains(homepage, 'class="site-animated-icon"')
                self.assertContains(homepage, 'Animated icon by Example Creator via Flaticon')

    def test_clients_and_partners_render_before_the_contact_cta(self):
        ClientPartner.objects.create(
            kind='client',
            name='Northstar Client',
            logo='home/relationships/northstar.png',
        )
        ClientPartner.objects.create(
            kind='partner',
            name='Cloud Partner',
            description='Scalable infrastructure services.',
            tags=['Cloud infrastructure', 'SaaS'],
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Trusted by <span>Industry Leaders</span>')
        self.assertContains(response, 'Northstar Client')
        self.assertContains(response, 'Powered by <span>Leading Partners</span>')
        self.assertContains(response, 'Cloud Partner')
        self.assertContains(response, 'Scalable infrastructure services.')
        self.assertContains(response, 'Cloud infrastructure')
        self.assertContains(response, 'SaaS')
        self.assertLess(
            response.content.index(b'home-clients-title'),
            response.content.index(b'home-partners-title'),
        )
        self.assertLess(
            response.content.index(b'home-partners-title'),
            response.content.index(b'home-cta-title'),
        )

    def test_regular_homepage_renders_services_products_and_published_articles(self):
        HomePage.objects.create(
            products_section_eyebrow='Homepage product eyebrow',
            products_section_heading='Homepage product heading',
            products_section_description='Homepage product description',
        )
        Service.objects.create(
            title='Published service',
            short_description='Service description',
            description='Service details',
            status='published',
        )
        Product.objects.create(
            name='Published product',
            short_description='Product description',
            description='Product details',
            status='published',
        )
        author = CustomUser.objects.create_user(username='home-author', password='test-pass')
        Article.objects.create(
            title='Published insight',
            author=author,
            excerpt='Insight description',
            body='Insight details',
            status='published',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Published service')
        self.assertContains(response, 'We Offer a Wide Variety of IT Services')
        self.assertContains(response, 'class="service-feature-card"')
        self.assertContains(response, 'Published product')
        self.assertContains(response, 'Homepage product eyebrow')
        self.assertContains(response, 'Homepage product heading')
        self.assertContains(response, 'Homepage product description')
        self.assertContains(response, 'class="product-showcase-card"')
        self.assertContains(response, 'Published insight')

    def test_homepage_hides_the_services_section_when_disabled(self):
        HomePage.objects.create(featured_services=False)
        Service.objects.create(
            title='Published service',
            short_description='Service description',
            description='Service details',
            status='published',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="home-services"')

    def test_homepage_hides_the_product_section_when_disabled(self):
        HomePage.objects.create(featured_products=False)
        Product.objects.create(
            name='Published product',
            short_description='Product summary',
            description='Product details',
            status='published',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="home-product-showcase"')

    def test_homepage_reuses_about_sections_and_team_manager_profiles(self):
        HomePage.objects.create()
        AboutSection.objects.create(
            title='Homepage About introduction',
            section_type='introduction',
            content='About copy shared from About Manager.',
        )
        AboutSection.objects.create(
            title='Homepage highlight',
            section_type='why_choose',
            content='About highlight shared from About Manager.',
            data={'icon': '◎'},
        )
        TeamMember.objects.create(
            name='Homepage team member',
            designation='Product Engineer',
            biography='Profile reused from Team Manager.',
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'about-overview--home')
        self.assertContains(response, 'Homepage About introduction')
        self.assertContains(response, 'About highlight shared from About Manager.')
        self.assertContains(response, 'Homepage team member')
        self.assertContains(response, 'Our Amazing Team')
        self.assertContains(response, 'href="/about/"')
        self.assertContains(response, 'href="/team/"')
        self.assertContains(response, '99%')
        self.assertContains(response, '24/7')

    def test_homepage_about_and_team_sections_can_be_disabled(self):
        HomePage.objects.create(featured_about=False, featured_team=False)
        TeamMember.objects.create(name='Hidden homepage teammate', designation='Engineer')

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'about-overview--home')
        self.assertNotContains(response, 'team-section--home')
        self.assertNotContains(response, 'Hidden homepage teammate')


class HomeHeroCarouselTests(TestCase):
    def test_homepage_renders_full_screen_slides_with_individual_content(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                home = HomePage.objects.create()
                for order, heading in enumerate(('First slide title', 'Second slide title')):
                    HomeHeroSlide.objects.create(
                        home=home,
                        heading=heading,
                        subtitle=f'Slide {order + 1}',
                        description=f'Description for slide {order + 1}',
                        image=SimpleUploadedFile(
                            f'slide-{order + 1}.jpg',
                            b'fake-image',
                            content_type='image/jpeg',
                        ),
                        order=order,
                    )
                AboutSection.objects.create(
                    title='Statistics',
                    section_type='statistics',
                    content='',
                    data={'items': [{'value': '50+', 'label': 'Projects completed'}]},
                )

                response = self.client.get('/')

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'data-home-carousel')
                self.assertContains(response, 'First slide title')
                self.assertContains(response, 'Second slide title')
                self.assertContains(response, 'data-carousel-next')
                self.assertContains(response, 'Pause slideshow')
                self.assertContains(response, 'Projects completed')
                self.assertContains(response, 'id="home-content"')
                self.assertContains(response, '--slide-secondary-cta-background: #0b1730')
                self.assertContains(response, '--slide-secondary-cta-color: #67e8f9')
                self.assertContains(response, 'aria-hidden="true">→</span>')
