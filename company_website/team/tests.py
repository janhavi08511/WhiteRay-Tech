from django.test import TestCase

from company_website.site_settings.models import SiteSettings
from company_website.team.models import TeamMember


class TeamPageTests(TestCase):
    def test_team_page_renders_editable_headings_and_team_manager_profiles(self):
        SiteSettings.objects.create(
            team_page_heading='Team hero managed in Settings',
            team_page_description='Team introduction managed in Settings.',
            team_section_heading='Team cards managed in Settings',
        )
        TeamMember.objects.create(
            name='Managed profile',
            designation='AI Engineer',
            department='Engineering',
            biography='Biography maintained in Team Manager.',
            skills=['Python', 'Machine learning'],
            linkedin_url='https://www.linkedin.com/in/example',
            email='person@example.test',
        )

        response = self.client.get('/team/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Team hero managed in Settings')
        self.assertContains(response, 'Team introduction managed in Settings.')
        self.assertContains(response, 'Team cards managed in Settings')
        self.assertContains(response, 'Managed profile')
        self.assertContains(response, 'AI Engineer')
        self.assertContains(response, 'Biography maintained in Team Manager.')
        self.assertContains(response, 'Python')
        self.assertContains(response, 'LinkedIn')
        self.assertContains(response, 'Email')

    def test_team_page_hero_and_member_cards_can_be_hidden(self):
        SiteSettings.objects.create(
            team_page_hero_visible=False,
            team_section_visible=False,
        )
        TeamMember.objects.create(
            name='Hidden profile',
            designation='Developer',
        )

        response = self.client.get('/team/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="team-page-hero"')
        self.assertNotContains(response, 'class="team-member-grid"')
        self.assertNotContains(response, 'Hidden profile')

    def test_team_portrait_uses_square_cover_crop_with_top_focal_point(self):
        TeamMember.objects.create(
            name='Portrait alignment',
            designation='Engineer',
            profile_image='team/portrait.png',
        )

        response = self.client.get('/team/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="team-member-card__portrait"')
        self.assertContains(response, 'class="team-member-card__image"')
        self.assertContains(response, 'object-fit:cover')
        self.assertContains(response, 'object-position:50% 20%')
        self.assertContains(response, 'aspect-ratio:1 / 1')
        self.assertContains(response, 'width:180px')
        self.assertContains(response, 'height:180px')
