import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection, transaction
from django.utils.text import slugify

from company_website.about.models import AboutSection
from company_website.home.models import HomePage
from company_website.navigation.models import NavigationItem
from company_website.page_builder.models import Page, PageSection
from company_website.products.models import Product
from company_website.services.models import Service
from company_website.site_settings.models import SiteSettings
from company_website.team.models import TeamMember


class Command(BaseCommand):
    help = 'Replace CMS data with the supplied WhiteRay content backup.'
    source_backup_page_slug = 'source-content-backup'

    def add_arguments(self, parser):
        parser.add_argument('backup_file', help='Path to the JSON backup file.')
        import_mode = parser.add_mutually_exclusive_group()
        import_mode.add_argument(
            '--replace-all',
            action='store_true',
            help='Clear existing database rows before importing the backup.',
        )
        import_mode.add_argument(
            '--merge',
            action='store_true',
            help='Update matching content and preserve unrelated database rows.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate the backup and show planned record counts without writing.',
        )

    def handle(self, *args, **options):
        path = Path(options['backup_file']).expanduser()
        if not path.is_file():
            raise CommandError(f'Backup file does not exist: {path}')
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommandError(f'Could not read the backup JSON: {exc}') from exc

        self.validate_backup(data)
        planned_counts = self.record_counts(data)
        if options['dry_run']:
            self.write_counts('Validated backup; no database rows changed.', planned_counts)
            return
        if not options['replace_all'] and not options['merge']:
            raise CommandError('Choose --merge to preserve existing content or --replace-all to clear it.')
        if options['replace_all'] and connection.vendor != 'postgresql':
            raise CommandError('The replacement import is restricted to the configured PostgreSQL database.')

        with transaction.atomic():
            if options['replace_all']:
                call_command('flush', database='default', interactive=False, verbosity=0)
            author = get_user_model().objects.filter(
                username=settings.CMS_ADMIN_USERNAME,
                is_active=True,
                is_superuser=True,
            ).first()
            if not author:
                raise CommandError(
                    'The configured administrator was not recreated after flush. '
                    'Check CMS_ADMIN_USERNAME and CMS_ADMIN_PASSWORD in .env.'
                )
            self.import_data(data, author, merge=options['merge'])

        heading = 'Database rows merged from backup.' if options['merge'] else 'Database rows replaced from backup.'
        self.write_counts(heading, planned_counts)

    @classmethod
    def validate_backup(cls, data):
        if not isinstance(data, dict):
            raise CommandError('The backup root must be a JSON object.')
        required_sections = {
            'branding': dict,
            'hero': dict,
            'services': dict,
            'projects': dict,
            'contact': dict,
            'testimonials': list,
            'timeline': list,
            'team': dict,
            'clients': list,
            'cloudPartners': list,
        }
        for key, expected_type in required_sections.items():
            if not isinstance(data.get(key), expected_type):
                raise CommandError(f'Backup section "{key}" must be a {expected_type.__name__}.')

        cls.check_text(data['branding'], ('logoText', 'companyName', 'logoUrl', 'companyNameImageUrl', 'faviconUrl', 'footerLogoUrl', 'footerCompanyNameImageUrl'), 'branding')
        hero = data['hero']
        cls.check_text(hero, ('title', 'subtitle', 'description'), 'hero')
        cls.check_text_lengths(HomePage, {
            'hero_heading': hero['title'],
            'hero_subtitle': hero['subtitle'],
            'introduction': hero['description'],
        })
        cls.check_text_lengths(AboutSection, {'title': hero['title']})
        if not isinstance(hero.get('stats'), list) or not isinstance(hero.get('slides'), list) or not hero['slides']:
            raise CommandError('Hero stats and non-empty slides must be arrays.')
        for index, statistic in enumerate(hero['stats']):
            cls.check_text(statistic, ('label', 'value'), f'hero.stats[{index}]')
            cls.check_text_lengths(AboutSection, {'title': statistic['label']})
        for index, slide in enumerate(hero['slides']):
            cls.check_text(slide, ('title', 'subtitle', 'description', 'cta1', 'cta2', 'imageUrl'), f'hero.slides[{index}]')
            cls.check_text_lengths(HomePage, {
                'primary_cta_text': slide['cta1'],
                'secondary_cta_text': slide['cta2'],
                'hero_heading': slide['title'],
                'hero_subtitle': slide['subtitle'],
                'introduction': slide['description'],
            })

        services = data['services']
        cls.check_text(services, ('title', 'subtitle', 'description'), 'services')
        service_items = cls.check_items(services, 'items', 'services')
        service_slugs = set()
        for index, item in enumerate(service_items):
            cls.check_text(item, ('title', 'description', 'icon', 'imageUrl'), f'services.items[{index}]')
            cls.check_string_list(item, 'features', f'services.items[{index}]')
            cls.check_text_lengths(Service, {
                'title': item['title'],
                'short_description': item['description'],
                'icon': item['icon'],
            })
            slug = slugify(item['title'])
            if not slug or slug in service_slugs:
                raise CommandError(f'Service title at index {index} does not produce a unique slug.')
            service_slugs.add(slug)

        projects = data['projects']
        cls.check_text(projects, ('title', 'subtitle', 'description'), 'projects')
        project_items = cls.check_items(projects, 'items', 'projects')
        product_slugs = set()
        for index, item in enumerate(project_items):
            cls.check_text(item, ('id', 'title', 'description', 'imageUrl'), f'projects.items[{index}]')
            cls.check_string_list(item, 'tags', f'projects.items[{index}]')
            cls.check_text_lengths(Product, {
                'name': item['title'],
                'short_description': item['description'],
            })
            slug = slugify(item['title'])
            if not slug or slug in product_slugs:
                raise CommandError(f'Project title at index {index} does not produce a unique product slug.')
            product_slugs.add(slug)

        cls.check_text(data['contact'], ('phone', 'email', 'address'), 'contact')
        cls.check_text_lengths(SiteSettings, {
            'phone_number': data['contact']['phone'],
            'contact_email': data['contact']['email'],
            'office_address': data['contact']['address'],
            'company_name': data['branding']['companyName'],
            'tagline': data['branding']['logoText'],
            'website_description': hero['description'],
        })

        team = data['team']
        cls.check_text(team, ('title', 'subtitle', 'description'), 'team')
        members = cls.check_items(team, 'members', 'team')
        for index, member in enumerate(members):
            cls.check_text(member, ('name', 'position', 'bio', 'imageUrl', 'linkedin', 'email'), f'team.members[{index}]')
            cls.check_text_lengths(TeamMember, {
                'name': member['name'],
                'designation': member['position'],
                'biography': member['bio'],
                'linkedin_url': member['linkedin'],
                'email': member['email'],
            })

        for index, item in enumerate(data['timeline']):
            cls.check_text(item, ('year', 'title', 'description'), f'timeline[{index}]')
            cls.check_text_lengths(AboutSection, {'title': item['title']})

        for index, item in enumerate(data['testimonials']):
            cls.check_text(item, ('name', 'position', 'company', 'text'), f'testimonials[{index}]')
            if not isinstance(item.get('rating'), int) or isinstance(item.get('rating'), bool):
                raise CommandError(f'testimonials[{index}].rating must be an integer.')

        for index, item in enumerate(data['clients']):
            cls.check_text(item, ('name', 'logoUrl'), f'clients[{index}]')

        for index, item in enumerate(data['cloudPartners']):
            cls.check_text(item, ('name', 'logoUrl', 'description'), f'cloudPartners[{index}]')
            cls.check_string_list(item, 'certifications', f'cloudPartners[{index}]')

    @staticmethod
    def check_text(data, keys, location):
        if not isinstance(data, dict):
            raise CommandError(f'{location} must be an object.')
        for key in keys:
            if not isinstance(data.get(key), str):
                raise CommandError(f'{location}.{key} must be a string.')

    @staticmethod
    def check_items(data, key, location):
        items = data.get(key)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise CommandError(f'{location}.{key} must be an array of objects.')
        return items

    @classmethod
    def check_string_list(cls, data, key, location):
        value = data.get(key)
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise CommandError(f'{location}.{key} must be an array of strings.')

    @staticmethod
    def check_text_lengths(model, values):
        for field_name, value in values.items():
            maximum = model._meta.get_field(field_name).max_length
            if maximum and len(value) > maximum:
                raise CommandError(
                    f'{model._meta.label}.{field_name} allows {maximum} characters, '
                    f'but the backup value contains {len(value)}. No content was truncated.'
                )

    @staticmethod
    def record_counts(data):
        return {
            'services.Service': len(data['services']['items']),
            'products.Product': len(data['projects']['items']),
            'team.TeamMember': len(data['team']['members']),
            'about.AboutSection': 1 + len(data['timeline']) + 3,
            'navigation.NavigationItem': 5,
            'page_builder.Page': 2,
            'page_builder.PageSection': 1,
            'site_settings.SiteSettings': 1,
            'home.HomePage': 1,
            'raw_backup_sections': len(data),
        }

    @staticmethod
    def save_record(model, lookup, defaults, merge):
        if not merge:
            return model.objects.create(**lookup, **defaults)

        instances = list(model.objects.filter(**lookup).order_by('pk'))
        if not instances:
            return model.objects.create(**lookup, **defaults)

        for instance in instances:
            for field, value in defaults.items():
                setattr(instance, field, value)
            instance.save()
        return instances[0]

    @classmethod
    def import_data(cls, data, author, merge=False):
        hero = data['hero']
        first_slide = hero['slides'][0]
        cls.save_record(
            HomePage,
            {},
            {
                'hero_heading': hero['title'],
                'hero_subtitle': hero['subtitle'],
                'primary_cta_text': first_slide['cta1'],
                'primary_cta_url': '/services/',
                'secondary_cta_text': first_slide['cta2'],
                'secondary_cta_url': '/contact/',
                'introduction': hero['description'],
            },
            merge,
        )

        branding = data['branding']
        contact = data['contact']
        cls.save_record(
            SiteSettings,
            {},
            {
                'company_name': branding['companyName'],
                'tagline': branding['logoText'],
                'contact_email': contact['email'],
                'phone_number': contact['phone'],
                'office_address': contact['address'],
                'website_description': hero['description'],
            },
            merge,
        )

        for order, item in enumerate(data['services']['items'], start=1):
            slug = slugify(item['title'])
            cls.save_record(
                Service,
                {'slug': slug},
                {
                    'title': item['title'],
                    'short_description': item['description'],
                    'description': item['description'],
                    'icon': item['icon'],
                    'features': item['features'],
                    'order': order,
                    'status': 'published',
                    'featured': True,
                },
                merge,
            )

        for order, item in enumerate(data['projects']['items'], start=1):
            slug = slugify(item['title'])
            cls.save_record(
                Product,
                {'slug': slug},
                {
                    'name': item['title'],
                    'short_description': item['description'],
                    'description': item['description'],
                    'features': item['tags'],
                    'order': order,
                    'status': 'published',
                    'featured': True,
                },
                merge,
            )

        for order, member in enumerate(data['team']['members'], start=1):
            cls.save_record(
                TeamMember,
                {'name': member['name'], 'designation': member['position']},
                {
                    'biography': member['bio'],
                    'linkedin_url': member['linkedin'],
                    'email': member['email'],
                    'order': order,
                    'active': True,
                },
                merge,
            )

        cls.save_record(
            AboutSection,
            {'title': hero['title'], 'section_type': 'statistics'},
            {
                'content': hero['description'],
                'data': {'items': hero['stats']},
                'order': 1,
            },
            merge,
        )
        for order, item in enumerate(data['timeline'], start=2):
            cls.save_record(
                AboutSection,
                {'title': item['title'], 'section_type': 'history'},
                {
                    'content': item['description'],
                    'data': {'year': item['year']},
                    'order': order,
                },
                merge,
            )
        for order, (title, items) in enumerate((
            ('Testimonials', data['testimonials']),
            ('Clients', data['clients']),
            ('Cloud partners', data['cloudPartners']),
        ), start=10):
            cls.save_record(
                AboutSection,
                {'title': title, 'section_type': 'achievement'},
                {
                    'content': '',
                    'data': {'items': items},
                    'order': order,
                },
                merge,
            )

        cls.save_record(
            Page,
            {'slug': cls.source_backup_page_slug},
            {
                'title': 'Imported source content',
                'url_path': '/source-content/',
                'page_type': 'custom',
                'status': 'draft',
                'navigation_visible': False,
                'indexable': False,
                'author': author,
                'published_config': {'source_backup': data},
            },
            merge,
        )
        contact_page = cls.save_record(
            Page,
            {'slug': 'contact'},
            {
                'title': 'Contact',
                'url_path': '/contact/',
                'description': contact['address'],
                'page_template': 'contact',
                'page_type': 'contact',
                'navigation_visible': False,
                'status': 'published',
                'author': author,
            },
            merge,
        )
        cls.save_record(
            PageSection,
            {'page': contact_page, 'section_type': 'contact', 'order': 0},
            {
                'heading': 'Contact',
                'description': contact['address'],
                'config': contact,
                'enabled': True,
            },
            merge,
        )

        for order, (label, url) in enumerate((
            ('Home', '/'),
            ('Services', '/services/'),
            ('Projects', '/products/'),
            ('Team', '/team/'),
            ('Contact', '/contact/'),
        ), start=1):
            cls.save_record(
                NavigationItem,
                {'url': url},
                {'label': label, 'order': order, 'active': True},
                merge,
            )

    def write_counts(self, heading, counts):
        self.stdout.write(self.style.MIGRATE_HEADING(heading))
        for label, count in sorted(counts.items()):
            self.stdout.write(f'{label}: {count}')
