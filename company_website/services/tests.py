from django.test import TestCase
from django.urls import reverse

from company_website.about.models import AboutSection
from company_website.site_settings.models import SiteSettings
from .models import Service


class ServiceListTests(TestCase):
    def test_service_list_renders_published_services_and_active_process_steps(self):
        service = Service.objects.create(
            title='AI Engineering',
            short_description='AI systems for business workflows.',
            description='Service details.',
            status='published',
            features=['Model design', 'Deployment'],
        )
        AboutSection.objects.create(
            title='Test process step',
            section_type='process',
            content='We align on goals and requirements.',
            active=True,
        )
        AboutSection.objects.create(
            title='Unpublished step',
            section_type='process',
            content='This step should not appear.',
            active=False,
        )

        response = self.client.get(reverse('service_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, service.title)
        self.assertContains(
            response,
            'class="service-feature-card__link" href="/contact/">Learn more',
        )
        self.assertContains(response, 'service-feature-card__features')
        self.assertContains(response, 'service-feature-card__accent')
        self.assertContains(response, 'Test process step')
        self.assertNotContains(response, 'Unpublished step')

    def test_site_settings_control_services_page_copy_and_visibility(self):
        SiteSettings.objects.create(
            services_page_eyebrow='OUR CAPABILITIES',
            services_page_heading='Managed service heading',
            services_page_description='Managed service description.',
            services_process_visible=False,
        )
        service = Service.objects.create(
            title='Published capability',
            short_description='Summary.',
            description='Details.',
            status='published',
        )
        AboutSection.objects.create(
            title='Process that should be hidden',
            section_type='process',
            content='Process copy.',
            active=True,
        )

        response = self.client.get(reverse('service_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'OUR CAPABILITIES')
        self.assertContains(response, 'Managed service heading')
        self.assertContains(response, 'Managed service description.')
        self.assertContains(response, service.title)
        self.assertNotContains(response, 'Process that should be hidden')

    def test_service_detail_formats_benefit_objects_and_shows_selected_icon(self):
        service = Service.objects.create(
            title='AI Engineering',
            slug='ai-engineering-benefits',
            short_description='AI systems for business workflows.',
            description='Service details.',
            status='published',
            icon='Cloud',
            benefits={
                'benefits': [
                    {
                        'title': 'Faster operations',
                        'description': 'Automates repetitive work.',
                    },
                ],
            },
        )

        response = self.client.get(reverse('service_detail', args=[service.slug]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Faster operations')
        self.assertContains(response, 'Automates repetitive work.')
        self.assertContains(response, 'service-detail__icon')
        self.assertContains(response, '<svg', html=False)
        self.assertNotContains(response, "{'title':")
