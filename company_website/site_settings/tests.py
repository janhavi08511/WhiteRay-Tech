from io import BytesIO
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from company_website.page_builder.models import Page, PageSection
from .forms import ContactManagerForm, SiteSettingsForm
from .models import ContactInquiry, SiteSettings, validate_icon_overrides


class ContactInquiryTests(TestCase):
    def setUp(self):
        self.page = Page.objects.create(
            title='Contact Us',
            slug='contact',
            url_path='/contact/',
            page_type='contact',
            status='published',
        )
        PageSection.objects.create(
            page=self.page,
            section_type='contact',
            heading='Start a conversation',
            order=0,
        )

    def test_contact_page_renders_the_new_contact_layout(self):
        response = self.client.get('/contact/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'contact-page-hero')
        self.assertContains(response, 'Build Your')
        self.assertContains(response, 'Next Solution')
        self.assertContains(response, 'contact-info-card')
        self.assertContains(response, 'contact-form-card')
        self.assertContains(response, 'Security Verification')
        self.assertContains(response, 'contact-captcha-question')

    def test_contact_page_renders_configured_contact_details_and_map(self):
        SiteSettings.objects.create(
            contact_email='hello@example.test',
            phone_number='+1-555-0100',
            office_address='Nashik, Maharashtra',
            contact_map_embed_url='https://www.google.com/maps/embed?pb=example',
            icon_overrides={'phone': '✦'},
        )

        response = self.client.get('/contact/')

        self.assertContains(response, 'hello@example.test')
        self.assertContains(response, '+1-555-0100')
        self.assertContains(response, 'contact-method-icon--phone" aria-hidden="true">✦')
        self.assertContains(response, 'Nashik, Maharashtra')
        self.assertContains(response, 'contact-map-fallback')
        self.assertContains(response, 'https://www.google.com/maps/embed?pb=example')

    def test_valid_contact_submission_is_saved_for_cms_review(self):
        response = self.client.get('/contact/')
        captcha_answer = self.client.session['contact_captcha_answer']

        response = self.client.post('/contact/', {
            'name': 'Taylor Example',
            'email': 'taylor@example.test',
            'phone': '',
            'company': 'Example Co',
            'service_interest': 'AI Consultancy',
            'message': 'We would like to discuss a demo.',
            'captcha_answer': captcha_answer,
            'consent': 'on',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactInquiry.objects.count(), 1)
        inquiry = ContactInquiry.objects.get()
        self.assertTrue(inquiry.consent)
        self.assertEqual(inquiry.status, 'new')
        self.assertContains(response, 'No email was sent.')

    def test_invalid_contact_submission_shows_errors_without_saving(self):
        self.client.get('/contact/')
        response = self.client.post('/contact/', {
            'name': 'Taylor Example',
            'email': 'not-an-email',
            'service_interest': '',
            'message': '',
            'captcha_answer': self.client.session['contact_captcha_answer'],
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactInquiry.objects.count(), 0)
        self.assertContains(response, 'Enter a valid email address.')
        self.assertContains(response, 'This field is required.')

    def test_incorrect_contact_verification_is_rejected(self):
        self.client.get('/contact/')
        response = self.client.post('/contact/', {
            'name': 'Taylor Example',
            'email': 'taylor@example.test',
            'service_interest': 'A project inquiry',
            'message': 'Please contact me.',
            'captcha_answer': '0',
            'consent': 'on',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactInquiry.objects.count(), 0)
        self.assertContains(response, 'The verification answer is incorrect.')

    def test_contact_captcha_refresh_always_changes_the_question(self):
        self.client.get('/contact/')
        first_question = self.client.session['contact_captcha_question']
        first, second = (int(value) for value in first_question.split(' + '))

        with patch(
            'company_website.site_settings.forms.secrets.randbelow',
            side_effect=[first - 2, second - 2],
        ):
            response = self.client.get('/contact/?refresh_captcha=1')

        refreshed_question = self.client.session['contact_captcha_question']
        self.assertNotEqual(refreshed_question, first_question)
        self.assertContains(
            response,
            f'aria-label="Solve {refreshed_question} for verification"',
        )
        self.assertEqual(
            self.client.session['contact_captcha_answer'],
            str(sum(int(value) for value in refreshed_question.split(' + '))),
        )
        self.assertContains(response, '#contact-form-title')

    def test_header_and_footer_render_configured_branding(self):
        SiteSettings.objects.create(
            company_name='Northstar Systems',
            tagline='Technology with purpose',
            logo='brand/northstar-primary.png',
            alternative_logo='brand/northstar-footer.webp',
            logo_alt_text='Northstar company mark',
            logo_width=230,
            logo_height=58,
            logo_max_width=300,
            logo_tablet_width=148,
            logo_tablet_height=40,
            logo_mobile_width=120,
            logo_mobile_height=34,
            logo_alignment='center',
            logo_vertical_alignment='top',
            logo_fit='cover',
            logo_header_background='dark',
            footer_logo_width=194,
            footer_logo_height=56,
            footer_logo_background='transparent',
            logo_spacing=16,
            header_padding=14,
        )

        response = self.client.get('/about/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'src="/media/brand/northstar-primary.png"')
        self.assertContains(response, 'src="/media/brand/northstar-footer.webp"')
        self.assertContains(response, 'alt="Northstar company mark"')
        self.assertContains(response, 'data-logo-alignment="center"')
        self.assertContains(response, 'data-logo-fit="cover"')
        self.assertContains(response, 'data-logo-background="dark"')
        self.assertContains(response, 'data-logo-background="transparent"')
        self.assertContains(response, 'width="194" height="56"')
        self.assertContains(
            response,
            '--footer-logo-width:194px;--footer-logo-height:56px',
        )
        self.assertContains(response, 'Northstar Systems')
        self.assertContains(response, 'Technology with purpose')
        self.assertContains(response, '--logo-tablet-width:148px')
        self.assertContains(response, '--header-padding:14px')

    def test_reference_footer_renders_admin_managed_links_and_contact_details(self):
        SiteSettings.objects.create(
            footer_company_links=[
                {'label': 'Company story', 'url': '/about/'},
                {'label': 'Our people', 'url': '/team/'},
            ],
            footer_privacy_url='/privacy-policy/',
            footer_terms_label='Terms of Service',
            footer_terms_url='/terms-of-service/',
            footer_copyright_text='All rights reserved.',
            phone_number='+1-555-0100',
            contact_email='hello@example.test',
            office_address='Nashik, Maharashtra',
            social_links={'LinkedIn': 'https://www.linkedin.com/company/example/'},
        )

        response = self.client.get('/about/')

        self.assertContains(response, 'footer--reference')
        self.assertContains(response, 'Company')
        self.assertContains(response, 'href="/about/">Company story</a>')
        self.assertContains(response, 'href="/privacy-policy/">Privacy Policy</a>')
        self.assertContains(response, 'href="/terms-of-service/">Terms of Service</a>')
        self.assertContains(response, 'AI Consultancy')
        self.assertContains(response, 'Document Intelligence')
        self.assertContains(response, 'Workflow Automation')
        self.assertContains(response, 'Jigyasa')
        self.assertContains(response, 'Vyavastha')
        self.assertContains(response, 'Pravartak ERP')
        self.assertContains(response, 'href="tel:+1-555-0100"')
        self.assertContains(response, 'href="mailto:hello@example.test"')
        self.assertContains(response, 'Nashik, Maharashtra, India')
        self.assertContains(response, 'footer-social-link')
        self.assertContains(response, 'footer-back-to-top')

    def test_company_name_image_replaces_text_while_preserving_the_symbol(self):
        SiteSettings.objects.create(
            company_name='Northstar Systems',
            logo='brand/northstar-symbol.png',
            company_name_image='brand/northstar-wordmark.webp',
            company_name_image_alt_text='Northstar Systems wordmark',
            logo_display_mode='image_and_name',
        )

        response = self.client.get('/about/')
        content = response.content.decode()
        header = content.split('<header class="site-header"', 1)[1].split('</header>', 1)[0]
        footer = content.split('<div class="footer-brand">', 1)[1].split('</div>', 1)[0]

        self.assertIn('src="/media/brand/northstar-symbol.png"', header)
        self.assertIn('src="/media/brand/northstar-wordmark.webp"', header)
        self.assertIn('alt="Northstar Systems wordmark"', header)
        self.assertNotIn('<strong>Northstar Systems</strong>', header)
        self.assertIn('src="/media/brand/northstar-wordmark.webp"', footer)
        self.assertNotIn('<strong>Northstar Systems</strong>', footer)

    def test_text_only_mode_keeps_text_when_a_company_name_image_exists(self):
        SiteSettings.objects.create(
            company_name='Text-first brand',
            company_name_image='brand/company-wordmark.png',
            logo_display_mode='text_only',
        )

        response = self.client.get('/about/')
        header = response.content.decode().split('<header class="site-header"', 1)[1].split('</header>', 1)[0]

        self.assertIn('<strong>Text-first brand</strong>', header)
        self.assertNotIn('class="brand-name-image"', header)

    def test_header_and_footer_fall_back_to_company_name_without_logo(self):
        SiteSettings.objects.create(
            company_name='Text-only brand',
            logo_display_mode='image_only',
        )

        response = self.client.get('/about/')

        self.assertContains(response, '<strong>Text-only brand</strong>')
        self.assertNotContains(response, 'class="brand-logo"')

    def test_branding_form_preserves_settings_omitted_from_older_posts(self):
        settings = SiteSettings.objects.create(
            logo_fit='cover',
            logo_tablet_width=204,
            logo_alignment='right',
            company_name_image_alt_text='Stored wordmark alt text',
        )
        form = SiteSettingsForm(
            data={
                'logo_width': '176',
                'logo_height': '48',
                'logo_display_mode': 'image_and_name',
            },
            instance=settings,
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['logo_fit'], 'cover')
        self.assertEqual(form.cleaned_data['logo_tablet_width'], 204)
        self.assertEqual(form.cleaned_data['logo_alignment'], 'right')
        self.assertEqual(
            form.cleaned_data['company_name_image_alt_text'],
            'Stored wordmark alt text',
        )

    def test_branding_form_accepts_footer_logo_size_and_background_settings(self):
        form = SiteSettingsForm(data={
            'logo_width': 176,
            'logo_height': 48,
            'logo_display_mode': 'image_and_name',
            'footer_logo_width': 194,
            'footer_logo_height': 56,
            'footer_logo_background': 'transparent',
            'footer_company_links': '[{"label":"Our Team","url":"/team/"}]',
            'footer_service_links': '[{"label":"Consulting","url":"/services/consulting/"}]',
            'footer_product_links': '[{"label":"Jigyasa Suite","url":"/products/jigyasa/"}]',
            'footer_location_text': 'Nashik, India',
            'footer_privacy_url': '/privacy-policy/',
            'footer_terms_url': '/terms-of-service/',
            'footer_copyright_text': 'Copyright notice',
        })

        self.assertTrue(form.is_valid(), form.errors)
        settings = form.save(commit=False)
        self.assertEqual(settings.footer_logo_width, 194)
        self.assertEqual(settings.footer_logo_height, 56)
        self.assertEqual(settings.footer_logo_background, 'transparent')
        self.assertEqual(settings.footer_company_links, [{'label': 'Our Team', 'url': '/team/'}])
        self.assertEqual(settings.footer_service_links, [{'label': 'Consulting', 'url': '/services/consulting/'}])
        self.assertEqual(settings.footer_product_links, [{'label': 'Jigyasa Suite', 'url': '/products/jigyasa/'}])
        self.assertEqual(settings.footer_location_text, 'Nashik, India')
        self.assertEqual(settings.footer_privacy_url, '/privacy-policy/')
        self.assertEqual(settings.footer_terms_url, '/terms-of-service/')
        self.assertEqual(settings.footer_copyright_text, 'Copyright notice')

    def test_brand_logo_form_rejects_svg_uploads(self):
        form = SiteSettingsForm(
            data={
                'logo_width': '176',
                'logo_height': '48',
                'logo_display_mode': 'image_and_name',
            },
            files={
                'logo': SimpleUploadedFile(
                    'company-logo.svg',
                    b'<svg xmlns="http://www.w3.org/2000/svg"></svg>',
                    content_type='image/svg+xml',
                ),
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn('logo', form.errors)

    def test_company_name_image_form_accepts_webp_and_rejects_svg(self):
        image_buffer = BytesIO()
        Image.new('RGB', (16, 8), 'blue').save(image_buffer, format='WEBP')

        valid = SiteSettingsForm(
            data={
                'logo_width': 176,
                'logo_height': 48,
                'logo_display_mode': 'image_and_name',
            },
            files={
                'company_name_image': SimpleUploadedFile(
                    'company-wordmark.webp',
                    image_buffer.getvalue(),
                    content_type='image/webp',
                ),
            },
        )
        self.assertTrue(valid.is_valid(), valid.errors)

        invalid = SiteSettingsForm(
            data={
                'logo_width': 176,
                'logo_height': 48,
                'logo_display_mode': 'image_and_name',
            },
            files={
                'company_name_image': SimpleUploadedFile(
                    'company-wordmark.svg',
                    b'<svg xmlns="http://www.w3.org/2000/svg"></svg>',
                    content_type='image/svg+xml',
                ),
            },
        )
        self.assertFalse(invalid.is_valid())
        self.assertIn('company_name_image', invalid.errors)

    def test_header_cta_rejects_non_web_url_schemes(self):
        unsafe = SiteSettingsForm(data={
            'header_cta_text': 'Open',
            'header_cta_url': 'javascript:alert(1)',
        })
        self.assertFalse(unsafe.is_valid())
        self.assertIn('header_cta_url', unsafe.errors)

        local = SiteSettingsForm(data={
            'header_cta_text': 'Open',
            'header_cta_url': '/contact/',
            'logo_width': 176,
            'logo_height': 48,
            'logo_display_mode': 'image_and_name',
        })
        self.assertTrue(local.is_valid(), local.errors)

    def test_contact_map_setting_accepts_only_google_maps_embed_urls(self):
        valid = ContactManagerForm(data={
            'contact_map_embed_url': 'https://www.google.com/maps/embed?pb=example',
        })
        self.assertTrue(valid.is_valid(), valid.errors)

        invalid = ContactManagerForm(data={
            'contact_map_embed_url': 'https://example.test/maps/embed',
        })
        self.assertFalse(invalid.is_valid())
        self.assertIn('contact_map_embed_url', invalid.errors)

    def test_branding_images_allow_other_pillow_extensions(self):
        image_buffer = BytesIO()
        Image.new('RGB', (16, 16), 'red').save(image_buffer, format='GIF')
        image_buffer.seek(0)

        form = SiteSettingsForm(
            data={
                'logo_width': 176,
                'logo_height': 48,
                'logo_display_mode': 'image_and_name',
            },
            files={
                'favicon': SimpleUploadedFile(
                    'favicon.gif',
                    image_buffer.getvalue(),
                    content_type='image/gif',
                ),
            },
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_icon_picker_values_are_saved_for_site_and_about_highlights(self):
        form = SiteSettingsForm(data={
            'logo_width': 176,
            'logo_height': 48,
            'logo_display_mode': 'image_and_name',
            'about_highlights': (
                '[{"icon":"✦","title":"Innovation","description":"Built for change."}]'
            ),
            'site_icon_arrow_right': '✦',
            'about_highlight_icon_0': '☼',
        })

        self.assertTrue(form.is_valid(), form.errors)
        settings = form.save(commit=False)
        self.assertEqual(settings.icon_overrides['arrow_right'], '✦')
        self.assertEqual(settings.about_highlights[0]['icon'], '☼')
        self.assertIn('data-icon-picker', form.fields['site_icon_arrow_right'].widget.attrs)

    def test_icon_settings_reject_non_string_values(self):
        with self.assertRaises(ValidationError):
            validate_icon_overrides({'arrow_right': []})
