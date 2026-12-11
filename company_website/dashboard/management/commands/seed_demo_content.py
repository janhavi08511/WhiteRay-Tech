import html
from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from company_website.about.models import AboutSection
from company_website.content.models import Article, ContentCategory, ContentTag
from company_website.dashboard.models import DemoContentRecord
from company_website.home.models import HomePage
from company_website.media_manager.models import MediaAsset
from company_website.navigation.models import NavigationItem
from company_website.page_builder.models import Page, PageSection
from company_website.products.models import Product
from company_website.seo.models import SEOSettings
from company_website.services.models import Service
from company_website.site_settings.models import ContactInquiry, SiteSettings
from company_website.team.models import TeamMember
from company_website.theme.models import ThemeSettings

from company_website.dashboard.seed_demo_data import ARTICLES, PRODUCTS, SERVICES, TEAM


class Command(BaseCommand):
    help = 'Create safe, editable sample content for the existing CMS.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show planned changes and roll them back.')
        parser.add_argument(
            '--force-demo-update',
            action='store_true',
            help='Update only records previously created and marked by this command.',
        )

    def handle(self, *args, **options):
        self.dry_run = options['dry_run']
        self.force_update = options['force_demo_update']
        self.counts = defaultdict(lambda: defaultdict(int))
        self.notes = []

        username = settings.CMS_ADMIN_USERNAME.strip()
        self.author = get_user_model().objects.filter(
            username=username,
            is_active=True,
            is_superuser=True,
        ).first()
        if not self.author:
            raise CommandError(
                'The configured active administrator is missing. Run migrate after setting CMS_ADMIN_USERNAME and CMS_ADMIN_PASSWORD in .env.'
            )

        with transaction.atomic():
            self.seed_all()
            if self.dry_run:
                transaction.set_rollback(True)

        self.print_summary()
        if any(values.get('failed', 0) for values in self.counts.values()):
            raise CommandError('Some demo records failed. Review the failures above.')

    def seed_all(self):
        assets = {}
        asset_specs = [
            ('hero-ai-overview', 'AI and software solutions', 'technology'),
            *[(item['asset'], item['asset_title'], 'technology') for item in SERVICES],
            *[(item['asset'], item['asset_title'], 'technology') for item in PRODUCTS],
            *[(item['asset'], item['asset_title'], 'avatar') for item in TEAM],
            *[(f"article-{item['slug']}", item['title'], 'technology') for item in ARTICLES],
            ('contact-inquiry', 'Contact and collaboration', 'technology'),
        ]
        for key, title, kind in asset_specs:
            assets[key] = self.seed_asset(key, title, kind)

        self.seed_home(assets.get('hero-ai-overview'))
        self.seed_services(assets)
        self.seed_products(assets)
        self.seed_team(assets)
        self.seed_articles(assets)
        self.seed_about_sections()
        self.seed_site_settings()
        self.seed_theme()
        self.seed_seo(assets.get('hero-ai-overview'))
        self.seed_navigation()
        self.seed_contact_page(assets.get('contact-inquiry'))

    def seed_asset(self, key, title, kind):
        asset, status, managed = self.seed_object(
            f'media:{key}',
            MediaAsset,
            {'name': f'Demo illustration - {title}'},
            {
                'name': f'Demo illustration - {title}',
                'alt_text': f'Locally generated illustrative demo asset: {title}.',
                'uploaded_by': self.author,
            },
        )
        if not asset or not managed:
            return None
        if status in ('created', 'updated') and not self.dry_run and not asset.file:
            filename = f'{slugify(key)}.svg'
            svg = self.build_svg(title, kind)
            asset.file.save(filename, ContentFile(svg.encode('utf-8')), save=True)
            self.note(f'Generated local SVG asset: {asset.file.name}')
        return asset

    @staticmethod
    def build_svg(title, kind):
        safe_title = html.escape(title)
        initials = ''.join(word[0] for word in title.split()[:2]).upper() or 'D'
        if kind == 'avatar':
            return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-labelledby="title">
<title id="title">{safe_title} - fictional profile placeholder</title>
<defs><linearGradient id="bg" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#0f172a"/><stop offset="1" stop-color="#2563eb"/></linearGradient></defs>
<rect width="512" height="512" rx="48" fill="url(#bg)"/><circle cx="256" cy="205" r="118" fill="#dbeafe" opacity=".18"/>
<text x="256" y="238" text-anchor="middle" fill="#fff" font-family="Arial,sans-serif" font-size="112" font-weight="700">{initials}</text>
<text x="256" y="420" text-anchor="middle" fill="#dbeafe" font-family="Arial,sans-serif" font-size="24">FICTIONAL DEMO PROFILE</text></svg>'''
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-labelledby="title">
<title id="title">{safe_title} - illustrative demo artwork</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0f172a"/><stop offset="1" stop-color="#1d4ed8"/></linearGradient><linearGradient id="card" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#eff6ff"/><stop offset="1" stop-color="#bfdbfe"/></linearGradient></defs>
<rect width="1200" height="630" rx="36" fill="url(#bg)"/><circle cx="970" cy="105" r="210" fill="#38bdf8" opacity=".18"/><circle cx="1060" cy="510" r="265" fill="#60a5fa" opacity=".13"/>
<rect x="690" y="120" width="370" height="350" rx="28" fill="url(#card)" opacity=".96"/><rect x="735" y="170" width="270" height="22" rx="11" fill="#1e3a8a" opacity=".76"/>
<rect x="735" y="220" width="220" height="14" rx="7" fill="#3b82f6" opacity=".65"/><rect x="735" y="256" width="250" height="14" rx="7" fill="#3b82f6" opacity=".42"/>
<circle cx="770" cy="350" r="34" fill="#2563eb"/><circle cx="880" cy="350" r="34" fill="#38bdf8"/><circle cx="990" cy="350" r="34" fill="#0f172a" opacity=".7"/>
<path d="M804 350h42m68 0h42" stroke="#1e3a8a" stroke-width="8" stroke-linecap="round"/><text x="100" y="255" fill="#93c5fd" font-family="Arial,sans-serif" font-size="22" font-weight="700">WHITE RAY TECHNOLOGIES · DEMO</text>
<text x="100" y="330" fill="#fff" font-family="Arial,sans-serif" font-size="44" font-weight="700">{safe_title}</text><text x="100" y="380" fill="#dbeafe" font-family="Arial,sans-serif" font-size="24">Original, locally generated illustrative artwork</text></svg>'''

    def seed_home(self, hero_asset):
        values = {
            'hero_heading': 'Transform Data, Documents & Decisions with Intelligence',
            'hero_subtitle': 'Build smarter business operations with AI-powered automation, enterprise software, and intelligent digital solutions.',
            'primary_cta_text': 'Explore Our Solutions',
            'primary_cta_url': '/services/',
            'secondary_cta_text': 'Talk to Our Experts',
            'secondary_cta_url': '/contact/',
            'introduction': 'WhiteRay Technologies builds practical intelligent software and digital solutions. Statistics, product concepts, and team profiles on this demo site are illustrative samples, not verified company claims.',
            'featured_services': True,
            'featured_products': True,
        }
        if hero_asset and hero_asset.file:
            values['hero_image'] = hero_asset.file.name
        current = HomePage.objects.first()
        can_adopt = lambda row: (
            row.hero_heading == 'Build software that moves your business forward'
            and row.hero_subtitle == 'Modern digital products, engineering, and support.'
            and row.primary_cta_text == 'Explore Services'
            and row.primary_cta_url == '/services/'
            and row.secondary_cta_text == 'Contact Us'
            and row.secondary_cta_url == '/contact/'
            and not row.introduction
            and not row.hero_image
            and row.featured_services is True
            and row.featured_products is True
        )
        self.seed_singleton('home:homepage', HomePage, values, can_adopt, existing=current)

    def seed_services(self, assets):
        for item in SERVICES:
            asset = assets.get(item['asset'])
            values = {key: value for key, value in item.items() if key not in ('asset', 'asset_title')}
            values['status'] = 'published'
            values['icon'] = f"demo:{item['slug']}"
            if asset and asset.file:
                values['cover_image'] = asset.file.name
            self.seed_object(
                f"service:{item['slug']}",
                Service,
                {'slug': item['slug']},
                values,
            )

    def seed_products(self, assets):
        for item in PRODUCTS:
            asset = assets.get(item['asset'])
            values = {key: value for key, value in item.items() if key not in ('asset', 'asset_title')}
            values.update({'status': 'published', 'featured': True})
            if asset and asset.file:
                values['cover_image'] = asset.file.name
                values['logo'] = asset.file.name
            self.seed_object(
                f"product:{item['slug']}",
                Product,
                {'slug': item['slug']},
                values,
            )

    def seed_team(self, assets):
        for item in TEAM:
            asset = assets.get(item['asset'])
            values = {key: value for key, value in item.items() if key not in ('slug', 'asset', 'asset_title')}
            values.update({'active': True, 'email': '', 'linkedin_url': '', 'github_url': ''})
            if asset and asset.file:
                values['profile_image'] = asset.file.name
            self.seed_object(
                f"team:{item['slug']}",
                TeamMember,
                {'name': item['name']},
                values,
            )

    def seed_articles(self, assets):
        category_cache = {}
        tag_cache = {}
        now = timezone.now()
        for index, item in enumerate(ARTICLES):
            category_slug = slugify(item['category'])
            if category_slug not in category_cache:
                category, _, _ = self.seed_object(
                    f"category:{category_slug}",
                    ContentCategory,
                    {'name': item['category']},
                    {'name': item['category'], 'slug': category_slug},
                )
                category_cache[category_slug] = category
            tag_objects = []
            for tag_name in item['tags']:
                tag_slug = slugify(tag_name)
                if tag_slug not in tag_cache:
                    tag, _, _ = self.seed_object(
                        f'tag:{tag_slug}',
                        ContentTag,
                        {'name': tag_name},
                        {'name': tag_name, 'slug': tag_slug},
                    )
                    tag_cache[tag_slug] = tag
                if tag_cache[tag_slug]:
                    tag_objects.append(tag_cache[tag_slug])
            asset = assets.get(f"article-{item['slug']}")
            values = {
                'title': item['title'],
                'slug': item['slug'],
                'author': self.author,
                'category': category_cache[category_slug],
                'excerpt': f"Sample educational article. {item['excerpt']}",
                'body': item['body'],
                'status': 'published',
                'scheduled_at': None,
                'published_at': now - timedelta(days=(index + 1) * 3),
                'seo_title': item['seo_title'],
                'seo_description': item['seo_description'],
            }
            if asset and asset.file:
                values['featured_image'] = asset.file.name
            self.seed_object(
                f"article:{item['slug']}",
                Article,
                {'slug': item['slug']},
                values,
                relations={'tags': tag_objects},
            )

    def seed_about_sections(self):
        self.seed_about(
            'about:introduction',
            'About the company',
            'introduction',
            'We help businesses transform their operations through intelligent software, AI-powered automation, and modern digital technologies. Our approach combines technical expertise, practical problem-solving, and a focus on measurable business outcomes.',
            1,
        )
        self.seed_about(
            'about:mission',
            'Our mission',
            'mission',
            'Make advanced technology practical, accessible, and valuable for businesses.',
            2,
        )
        self.seed_about(
            'about:vision',
            'Our vision',
            'vision',
            'Build a future where intelligent software simplifies complex business operations.',
            3,
        )
        self.seed_about(
            'about:values',
            'Core values',
            'values',
            'Innovation, transparency, customer focus, quality, continuous learning, and responsible technology guide this illustrative company profile.',
            4,
        )
        self.seed_about(
            'about:statistics',
            'Illustrative demo statistics',
            'statistics',
            'The figures below are fictional sample values for layout demonstration only. They are not verified company achievements.',
            5,
            {'items': [
                {'value': '50+', 'label': 'Projects completed'},
                {'value': '30+', 'label': 'Business solutions'},
                {'value': '20+', 'label': 'Technology specialists'},
                {'value': '10+', 'label': 'Industry domains'},
            ]},
        )
        for index, (title, content) in enumerate([
            ('Innovation-driven solutions', 'We explore emerging technologies only when they address a clear user or business need.'),
            ('Business-focused development', 'We begin with operating context and success criteria, then shape technology around the work people need to do.'),
            ('Scalable architecture', 'We favor understandable components, explicit boundaries, and measured growth over premature complexity.'),
            ('Quality and reliability', 'We use testing, review, and operational feedback to make software easier to trust and maintain.'),
        ], start=1):
            self.seed_about(f'about:why-{index}', title, 'why_choose', content, 10 + index)
        for index, (title, content) in enumerate([
            ('Discovery and requirement analysis', 'Clarify the people, workflows, data, constraints, and outcomes that define the problem.'),
            ('Solution architecture and planning', 'Choose a small, testable design and agree on interfaces, risks, and a delivery sequence.'),
            ('Design and development', 'Build accessible, maintainable features in reviewable increments with stakeholder feedback.'),
            ('Testing and quality assurance', 'Check expected behavior, edge cases, privacy, accessibility, and failure recovery before release.'),
            ('Deployment and continuous support', 'Release with monitoring, documentation, a rollback path, and a plan for ongoing improvement.'),
        ], start=1):
            self.seed_about(f'about:process-{index}', title, 'process', content, 20 + index)

    def seed_about(self, key, title, section_type, content, order, data=None):
        self.seed_object(
            key,
            AboutSection,
            {'title': title, 'section_type': section_type},
            {
                'title': title,
                'section_type': section_type,
                'content': content,
                'data': data or {},
                'order': order,
                'active': True,
            },
        )

    def seed_site_settings(self):
        defaults = {
            'tagline': 'Transforming Business Ideas into Intelligent Digital Solutions.',
            'contact_email': 'contact@example.com',
            'phone_number': '+1 555 0100 (demo placeholder)',
            'office_address': 'Demo address placeholder - replace with a verified business address.',
            'social_links': {
                'linkedin': 'https://example.com/demo-linkedin',
                'github': 'https://example.com/demo-github',
            },
            'header_notice': 'Demo website: sample statistics and team profiles are illustrative.',
            'footer_text': 'Demo content for WhiteRay Technologies. Verify all details before public use.',
            'website_description': 'An illustrative AI and software development company demo focused on workflow automation, intelligent documents, enterprise software, analytics, and cloud solutions.',
        }
        marker = DemoContentRecord.objects.filter(seed_key='site:settings').first()
        if marker:
            self.seed_singleton('site:settings', SiteSettings, defaults, lambda row: False)
            return
        site = SiteSettings.objects.first()
        if not site:
            self.seed_singleton('site:settings', SiteSettings, defaults, lambda row: False)
            return
        changed = []
        fields = {field.name for field in SiteSettings._meta.concrete_fields}
        for field_name, value in defaults.items():
            if field_name not in fields:
                self.note(f'Skipped optional SiteSettings field not present: {field_name}')
                continue
            current = getattr(site, field_name)
            if not current:
                setattr(site, field_name, value)
                changed.append(field_name)
        if changed:
            if not self.dry_run:
                site.save(update_fields=changed)
            self.record_result('site_settings.SiteSettings', 'updated')
        else:
            self.record_result('site_settings.SiteSettings', 'skipped')

    def seed_theme(self):
        if ThemeSettings.objects.exists():
            self.record_result('theme.ThemeSettings', 'skipped')
            self.note('Existing theme settings were preserved.')
            return
        self.seed_singleton(
            'theme:settings',
            ThemeSettings,
            {
                'primary_color': '#1d4ed8',
                'secondary_color': '#0f172a',
                'accent_color': '#38bdf8',
                'background_color': '#ffffff',
                'text_color': '#172033',
                'font_family': 'Inter, system-ui, sans-serif',
                'button_radius': 10,
                'active': True,
            },
            lambda row: False,
        )

    def seed_seo(self, og_asset):
        pages = {
            '/': {
                'title': 'AI and Software Development Solutions | WhiteRay Technologies',
                'description': 'Explore practical AI, automation, custom software, document intelligence, and enterprise technology solutions.',
                'keywords': 'AI development, software development, AI automation, document intelligence',
            },
            '/about/': {
                'title': 'About Our AI and Software Approach | WhiteRay Technologies',
                'description': 'Learn about the mission, values, and practical delivery approach behind this illustrative technology company demo.',
                'keywords': 'technology company, responsible AI, software delivery',
            },
            '/services/': {
                'title': 'AI, Automation, and Software Services | WhiteRay Technologies',
                'description': 'Explore AI consultancy, agents, document processing, computer vision, RAG, ERP, analytics, and software development.',
                'keywords': 'AI consultancy, workflow automation, custom software, ERP',
            },
            '/products/': {
                'title': 'Conceptual AI and ERP Products | WhiteRay Technologies',
                'description': 'Explore illustrative demos for AI agents, document intelligence, and modular ERP workflows.',
                'keywords': 'AI product demo, document intelligence, ERP concept',
            },
            '/content/': {
                'title': 'Technology Insights and Sample Articles | WhiteRay Technologies',
                'description': 'Read original educational sample articles about AI agents, RAG, document processing, ERP, and secure software.',
                'keywords': 'AI insights, enterprise software, technology articles',
            },
            '/contact/': {
                'title': 'Contact and Discuss a Technology Project | WhiteRay Technologies',
                'description': 'Send a demo inquiry about AI, software, automation, analytics, or enterprise technology requirements.',
                'keywords': 'contact AI software team, technology project inquiry',
            },
            '/team/': {
                'title': 'Fictional Demo Team Profiles | WhiteRay Technologies',
                'description': 'View fictional sample team profiles created for this editable website demonstration.',
                'keywords': 'demo profiles, technology team sample',
            },
        }
        marker = DemoContentRecord.objects.filter(seed_key='seo:settings').first()
        existing = SEOSettings.objects.filter(pk=marker.object_pk).first() if marker else SEOSettings.objects.first()
        if existing and not marker:
            current = existing.page_metadata if isinstance(existing.page_metadata, dict) else {}
            merged = dict(current)
            added = False
            for path, metadata in pages.items():
                if path not in merged:
                    merged[path] = metadata
                    added = True
            changed = []
            if added:
                existing.page_metadata = merged
                changed.append('page_metadata')
            if og_asset and og_asset.file and not existing.og_image:
                existing.og_image = og_asset.file.name
                changed.append('og_image')
            if changed:
                if not self.dry_run:
                    existing.save(update_fields=changed)
                self.record_result('seo.SEOSettings', 'updated')
            else:
                self.record_result('seo.SEOSettings', 'skipped')
            return
        values = {
            'title_suffix': ' | WhiteRay Technologies',
            'default_description': 'Illustrative AI and software development company website demo.',
            'default_keywords': 'AI, automation, software development, enterprise technology',
            'robots_txt': 'User-agent: *\nAllow: /',
            'page_metadata': pages,
        }
        if og_asset and og_asset.file:
            values['og_image'] = og_asset.file.name
        self.seed_singleton('seo:settings', SEOSettings, values, lambda row: False)

    def seed_navigation(self):
        top_level = [
            ('Home', '/'),
            ('About', '/about/'),
            ('Services', '/services/'),
            ('Products', '/products/'),
            ('Insights', '/content/'),
            ('Contact Us', '/contact/'),
        ]
        parents = {}
        for order, (label, url) in enumerate(top_level, start=1):
            parent, _, _ = self.seed_object(
                f'navigation:top:{slugify(label)}',
                NavigationItem,
                {'url': url},
                {'label': label, 'url': url, 'order': order, 'active': True, 'new_window': False, 'parent': None},
            )
            parents[url] = parent

        for order, service in enumerate(SERVICES, start=1):
            self.seed_object(
                f"navigation:service:{service['slug']}",
                NavigationItem,
                {'url': f"/services/{service['slug']}/"},
                {
                    'label': service['title'],
                    'url': f"/services/{service['slug']}/",
                    'parent': parents.get('/services/'),
                    'order': order,
                    'active': True,
                    'new_window': False,
                },
            )
        for order, product in enumerate(PRODUCTS, start=1):
            self.seed_object(
                f"navigation:product:{product['slug']}",
                NavigationItem,
                {'url': f"/products/{product['slug']}/"},
                {
                    'label': product['name'],
                    'url': f"/products/{product['slug']}/",
                    'parent': parents.get('/products/'),
                    'order': order,
                    'active': True,
                    'new_window': False,
                },
            )

    def seed_contact_page(self, contact_asset):
        page_values = {
            'title': 'Contact Us',
            'slug': 'contact',
            'url_path': '/contact/',
            'description': 'Tell us about your business challenge or technology idea. This demo form stores inquiries for review in the CMS and does not send email.',
            'page_template': 'contact',
            'page_type': 'contact',
            'navigation_visible': False,
            'footer_visible': True,
            'indexable': True,
            'display_order': 60,
            'status': 'published',
            'publication_date': timezone.now(),
            'author': self.author,
            'seo_title': 'Contact and Discuss a Technology Project | WhiteRay Technologies',
            'seo_description': 'Send a demo inquiry about AI, software, automation, analytics, or enterprise technology requirements.',
        }
        if contact_asset and contact_asset.file:
            page_values['featured_image'] = contact_asset.file.name
        page, _, managed = self.seed_object(
            'page:contact',
            Page,
            {'slug': 'contact'},
            page_values,
            collision_lookups=({'url_path': '/contact/'},),
        )
        if not page or not managed:
            return
        self.seed_object(
            'page-section:contact:0',
            PageSection,
            {'page': page, 'order': 0},
            {
                'page': page,
                'order': 0,
                'section_type': 'contact',
                'heading': 'Start a conversation',
                'subtitle': 'Share a few details so the right demo workflow can be explored.',
                'description': 'Use this sample form to describe your needs. Do not enter sensitive personal, financial, or confidential information.',
                'enabled': True,
                'config': {},
            },
        )

    def seed_singleton(self, key, model, values, can_adopt, existing=None):
        marker = DemoContentRecord.objects.filter(seed_key=key).first()
        if marker:
            instance = model.objects.filter(pk=marker.object_pk).first()
            if not instance:
                self.record_result(model._meta.label, 'failed')
                self.note(f'{key}: demo marker points to a missing record; nothing was overwritten.')
                return None, 'failed', False
            return self.seed_object(key, model, {'pk': instance.pk}, values)

        if existing is None:
            existing = model.objects.first()
        if existing:
            if not can_adopt(existing):
                self.record_result(model._meta.label, 'skipped')
                self.note(f'{key}: existing non-demo singleton was preserved.')
                return existing, 'skipped', False
            self.apply_values(existing, values)
            if not self.dry_run:
                existing.save()
                DemoContentRecord.objects.create(
                    seed_key=key,
                    model_label=model._meta.label_lower,
                    object_pk=existing.pk,
                )
            self.record_result(model._meta.label, 'updated')
            return existing, 'updated', True
        return self.seed_object(key, model, {}, values)

    def seed_object(self, key, model, lookup, values, relations=None, collision_lookups=()):
        label = model._meta.label
        try:
            with transaction.atomic():
                marker = DemoContentRecord.objects.filter(seed_key=key).first()
                managed = marker is not None
                if marker and marker.model_label != model._meta.label_lower:
                    raise ValueError(f'{key}: demo marker belongs to {marker.model_label}, not {model._meta.label_lower}.')
                instance = model.objects.filter(pk=marker.object_pk).first() if marker else None
                if marker and not instance:
                    instance = self.find_existing(model, lookup, collision_lookups)
                    if instance:
                        self.record_result(label, 'skipped')
                        self.note(f'{key}: stale demo marker collides with existing content; preserved it.')
                        return instance, 'skipped', False
                if not marker:
                    instance = self.find_existing(model, lookup, collision_lookups)
                    if instance:
                        self.record_result(label, 'skipped')
                        self.note(f'{key}: matching unmarked content already exists; preserved it.')
                        return instance, 'skipped', False

                created = instance is None
                if created:
                    instance, was_created = model.objects.get_or_create(
                        **lookup,
                        defaults=self.model_values(model, values),
                    )
                    if not was_created:
                        self.record_result(label, 'skipped')
                        self.note(f'{key}: a matching record appeared during seeding; preserved it.')
                        return instance, 'skipped', False
                    marker, _ = DemoContentRecord.objects.get_or_create(
                        seed_key=key,
                        defaults={
                            'model_label': model._meta.label_lower,
                            'object_pk': instance.pk,
                        },
                    )
                    if marker.model_label != model._meta.label_lower:
                        raise ValueError(f'{key}: demo marker belongs to {marker.model_label}, not {model._meta.label_lower}.')
                    if marker.object_pk != instance.pk:
                        marker.object_pk = instance.pk
                        marker.save(update_fields=['object_pk'])
                    managed = True
                    self.apply_values(instance, values)
                    instance.save()
                    self.apply_relations(instance, relations)
                    status = 'created'
                else:
                    if not self.force_update:
                        self.record_result(label, 'skipped')
                        return instance, 'skipped', True
                    changed = self.values_changed(instance, values) or self.relations_changed(instance, relations)
                    if not changed:
                        self.record_result(label, 'skipped')
                        return instance, 'skipped', True
                    self.apply_values(instance, values)
                    instance.save()
                    self.apply_relations(instance, relations)
                    marker.object_pk = instance.pk
                    marker.model_label = model._meta.label_lower
                    marker.save(update_fields=['object_pk', 'model_label'])
                    status = 'updated'
                self.record_result(label, status)
                return instance, self.reported_status(status), managed
        except Exception as exc:
            self.record_result(label, 'failed')
            self.note(f'{key}: {type(exc).__name__}: {exc}')
            return None, 'failed', False

    @staticmethod
    def find_existing(model, lookup, collision_lookups):
        for criteria in (lookup, *collision_lookups):
            match = model.objects.filter(**criteria).first()
            if match:
                return match
        return None

    @staticmethod
    def model_values(model, values):
        fields = {field.name for field in model._meta.concrete_fields}
        filtered = {name: value for name, value in values.items() if name in fields}
        missing = set(values) - fields
        if missing:
            raise ValueError(f'Unsupported model fields: {", ".join(sorted(missing))}')
        return filtered

    def apply_values(self, instance, values):
        fields = {field.name for field in instance._meta.concrete_fields}
        for name, value in values.items():
            if name in fields:
                setattr(instance, name, value)
            else:
                self.note(f'{instance._meta.label}: optional field {name} is unavailable and was skipped.')

    @staticmethod
    def values_changed(instance, values):
        for name, value in values.items():
            if not hasattr(instance, name):
                continue
            if getattr(instance, name) != value:
                return True
        return False

    @staticmethod
    def relations_changed(instance, relations):
        for name, values in (relations or {}).items():
            current = set(getattr(instance, name).values_list('pk', flat=True))
            desired = {value.pk for value in values}
            if current != desired:
                return True
        return False

    @staticmethod
    def apply_relations(instance, relations):
        for name, values in (relations or {}).items():
            getattr(instance, name).set(values)

    def record_result(self, label, status):
        if self.dry_run and status in ('created', 'updated'):
            status = f'would_{status}'
        self.counts[label][status] += 1

    def reported_status(self, status):
        return f'would_{status}' if self.dry_run and status in ('created', 'updated') else status

    def note(self, message):
        self.notes.append(message)

    def print_summary(self):
        self.stdout.write(self.style.MIGRATE_HEADING(
            'Demo content dry-run summary' if self.dry_run else 'Demo content seeding summary'
        ))
        for label in sorted(self.counts):
            values = self.counts[label]
            summary = ', '.join(f'{name}={values[name]}' for name in sorted(values))
            self.stdout.write(f'{label}: {summary}')
        totals = defaultdict(int)
        for values in self.counts.values():
            for status, count in values.items():
                totals[status] += count
        self.stdout.write(
            'Totals: ' + ', '.join(f'{name}={totals[name]}' for name in sorted(totals))
        )
        if self.notes:
            self.stdout.write('Notes:')
            for message in self.notes:
                self.stdout.write(f'- {message}')
