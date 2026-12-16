from django.test import TestCase

from company_website.about.models import AboutSection
from company_website.home.models import ClientPartner
from company_website.site_settings.models import SiteSettings


class AboutPageTests(TestCase):
    def test_about_page_renders_editable_intro_highlights_metrics_and_history(self):
        SiteSettings.objects.create(
            about_page_heading='About heading from settings',
            about_page_description='About description from settings.',
            about_partner_heading='Partner heading from settings',
            about_highlights=[
                {
                    'icon': '✦',
                    'title': 'Settings highlight',
                    'description': 'Settings highlight description.',
                },
            ],
        )
        AboutSection.objects.create(
            title='Manager introduction',
            section_type='introduction',
            content='Introduction maintained in About Manager.',
        )
        AboutSection.objects.create(
            title='Statistics',
            section_type='statistics',
            content='',
            data={'items': [{'value': '99%', 'label': 'Client satisfaction'}]},
        )
        AboutSection.objects.create(
            title='Manager highlight',
            section_type='why_choose',
            content='Highlight maintained in About Manager.',
            data={'icon': '◎'},
        )
        AboutSection.objects.create(
            title='A milestone',
            section_type='history',
            content='History maintained in About Manager.',
            data={'year': '2024'},
        )

        response = self.client.get('/about/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'About heading from settings')
        self.assertContains(response, 'Manager introduction')
        self.assertContains(response, 'Introduction maintained in About Manager.')
        self.assertContains(response, '99%')
        self.assertContains(response, 'Client satisfaction')
        self.assertContains(response, 'Manager highlight')
        self.assertNotContains(response, 'Settings highlight')
        self.assertContains(response, 'A milestone')
        self.assertContains(response, '2024')

    def test_about_page_sections_can_be_hidden_from_site_settings(self):
        SiteSettings.objects.create(
            about_trust_section_visible=False,
            about_page_hero_visible=False,
        )

        response = self.client.get('/about/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="about-page-hero"')
        self.assertNotContains(response, 'class="about-overview"')

    def test_about_page_shows_styled_client_and_partner_sections(self):
        ClientPartner.objects.create(kind='client', name='About page client')
        ClientPartner.objects.create(
            kind='partner',
            name='About page partner',
            tags=['Cloud infrastructure'],
        )

        response = self.client.get('/about/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'public.css?v=team-image-display-1')
        self.assertContains(response, 'class="relationship-section relationship-section--clients"')
        self.assertContains(response, 'About page client')
        self.assertContains(response, 'class="relationship-section relationship-section--partners"')
        self.assertContains(response, 'About page partner')
