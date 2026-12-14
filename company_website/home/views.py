from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.http import HttpResponse
from django.template.loader import render_to_string
from company_website.site_settings.forms import (
    ContactInquiryForm,
    contact_captcha_for_request,
)
from company_website.services.models import Service
from company_website.products.models import Product
from company_website.team.models import TeamMember
from company_website.about.models import AboutSection
from company_website.content.models import Article
from company_website.home.models import ClientPartner, HomeHeroSlide, HomePage
from company_website.site_settings.models import AnimatedSiteIcon, SiteSettings
from company_website.site_settings.icon_catalog import resolve_icon_overrides
from company_website.theme.models import ThemeSettings
from company_website.navigation.models import NavigationItem
from company_website.page_builder.models import Page
from company_website.seo.models import SEOSettings
from company_website.theme.utils import theme_css_variables

SOURCE_BACKUP_PAGE_SLUG = 'source-content-backup'


def global_context(request):
    site = SiteSettings.objects.order_by('pk').first() or SiteSettings()
    animated_icon_records = list(
        AnimatedSiteIcon.objects.filter(active=True).only(
            'placement',
            'file',
            'attribution_text',
            'attribution_url',
        )
    )
    animated_icon_credits = []
    seen_credits = set()
    for icon in animated_icon_records:
        credit = (icon.attribution_text, icon.attribution_url)
        if credit not in seen_credits:
            animated_icon_credits.append({
                'text': icon.attribution_text,
                'url': icon.attribution_url,
            })
            seen_credits.add(credit)
    theme = ThemeSettings.objects.filter(active=True).first()
    theme_preview = False
    preview_id = request.session.get('theme_preview_id')
    if (
        preview_id
        and request.user.is_authenticated
        and request.user.is_active
        and request.user.is_superuser
        and request.user.username == settings.CMS_ADMIN_USERNAME
        and settings.CMS_ADMIN_PASSWORD
    ):
        preview_theme = ThemeSettings.objects.filter(pk=preview_id, active=False).first()
        if preview_theme:
            theme = preview_theme
            theme_preview = True
        else:
            request.session.pop('theme_preview_id', None)
    seo_settings = SEOSettings.objects.first()
    metadata = seo_settings.page_metadata if seo_settings and isinstance(seo_settings.page_metadata, dict) else {}
    page_meta = metadata.get(request.path, {})
    if not isinstance(page_meta, dict):
        page_meta = {}
    source_page = Page.objects.filter(slug=SOURCE_BACKUP_PAGE_SLUG).only('published_config').first()
    backup_config = source_page.published_config if source_page else {}
    source_content = backup_config.get('source_backup') if isinstance(backup_config, dict) else None
    if not isinstance(source_content, dict):
        source_content = None
    backup_content = source_content or {}
    source_hero = backup_content.get('hero')
    source_projects = backup_content.get('projects')
    source_services = backup_content.get('services')
    source_team = backup_content.get('team')
    source_hero = source_hero if isinstance(source_hero, dict) else {}
    source_projects = source_projects if isinstance(source_projects, dict) else {}
    source_services = source_services if isinstance(source_services, dict) else {}
    source_team = source_team if isinstance(source_team, dict) else {}
    source_hero_stats = source_hero.get('stats', [])
    source_hero_slides = source_hero.get('slides', [])
    if not isinstance(source_hero_stats, list):
        source_hero_stats = []
    if not isinstance(source_hero_slides, list):
        source_hero_slides = []
    first_source_slide = source_hero_slides[0] if source_hero_slides else {}
    if not isinstance(first_source_slide, dict):
        first_source_slide = {}
    source_testimonials = backup_content.get('testimonials', [])
    source_clients = backup_content.get('clients', [])
    source_cloud_partners = backup_content.get('cloudPartners', [])
    if not isinstance(source_testimonials, list):
        source_testimonials = []
    if not isinstance(source_clients, list):
        source_clients = []
    if not isinstance(source_cloud_partners, list):
        source_cloud_partners = []
    return {
        'site': site,
        'site_icons': resolve_icon_overrides(site.icon_overrides),
        'animated_icons': {
            icon.placement: icon
            for icon in animated_icon_records
        },
        'animated_icon_credits': animated_icon_credits,
        'brand_name': site.company_name if site and site.company_name else 'WhiteRay Technologies',
        'site_description': site.website_description if site and site.website_description else '',
        'logo_width': site.logo_width if site else 176,
        'logo_height': site.logo_height if site else 48,
        'theme': theme,
        'theme_css_variables': theme_css_variables(theme),
        'theme_preview': theme_preview,
        'theme_appearance': getattr(theme, 'appearance', 'light'),
        'theme_pattern': getattr(theme, 'background_pattern_style', 'network'),
        'theme_animations_enabled': getattr(theme, 'animations_enabled', True),
        'theme_gradients_enabled': getattr(theme, 'gradients_enabled', True),
        'theme_hover_enabled': getattr(theme, 'hover_transitions_enabled', True),
        'seo_settings': seo_settings,
        'page_meta': page_meta,
        'source_content': source_content,
        'source_projects_title': source_projects.get('title', ''),
        'source_projects_subtitle': source_projects.get('subtitle', ''),
        'source_projects_description': source_projects.get('description', ''),
        'source_services_title': source_services.get('title', ''),
        'source_services_subtitle': source_services.get('subtitle', ''),
        'source_services_description': source_services.get('description', ''),
        'source_services_available': bool(source_services),
        'source_team_title': source_team.get('title', ''),
        'source_team_subtitle': source_team.get('subtitle', ''),
        'source_team_description': source_team.get('description', ''),
        'source_team_available': bool(source_team),
        'source_hero_stats': source_hero_stats,
        'source_hero_slides': source_hero_slides,
        'source_hero_title': source_hero.get('title', ''),
        'source_hero_subtitle': source_hero.get('subtitle', ''),
        'source_hero_description': source_hero.get('description', ''),
        'source_hero_primary_cta': first_source_slide.get('cta1', ''),
        'source_hero_secondary_cta': first_source_slide.get('cta2', ''),
        'source_testimonials': source_testimonials,
        'source_clients': source_clients,
        'source_cloud_partners': source_cloud_partners,
        'managed_clients': ClientPartner.objects.filter(kind='client', active=True),
        'managed_partners': ClientPartner.objects.filter(kind='partner', active=True),
        'nav_items': NavigationItem.objects.filter(active=True, parent=None).prefetch_related('children'),
        'footer_services': Service.objects.filter(status='published').only('title', 'slug')[:4],
        'footer_products': Product.objects.filter(status='published').only('name', 'slug')[:4],
    }


def about_sections_context(sections=None):
    sections = list(sections if sections is not None else AboutSection.objects.filter(active=True))
    statistics_section = next(
        (section for section in sections if section.section_type == 'statistics'),
        None,
    )
    about_statistics = (
        statistics_section.data.get('items', [])
        if statistics_section and isinstance(statistics_section.data, dict)
        else []
    )
    if not isinstance(about_statistics, list):
        about_statistics = []
    about_statistics = [
        {
            'value': str(item.get('value', '')),
            'label': str(item.get('label', '')),
        }
        for item in about_statistics
        if isinstance(item, dict) and item.get('value') and item.get('label')
    ][:4]
    feature_sections = [
        section for section in sections
        if section.section_type == 'why_choose'
    ][:4]
    detail_sections = [
        section for section in sections
        if section.section_type not in {
            'introduction', 'statistics', 'why_choose', 'process',
        }
        and not (
            section.section_type == 'achievement'
            and section.title.strip().casefold() in {'clients', 'cloud partners', 'partners'}
        )
    ]
    return {
        'about_sections': sections,
        'about_intro': next(
            (section for section in sections if section.section_type == 'introduction'),
            None,
        ),
        'about_features': [
            {
                'title': section.title,
                'content': section.content,
                'icon': (
                    section.data.get('icon', '✦')
                    if isinstance(section.data, dict)
                    else '✦'
                ),
            }
            for section in feature_sections
        ],
        'about_statistics': about_statistics,
        'about_default_statistics': [
            {'value': '99%', 'label': 'Client Satisfaction'},
            {'value': '24/7', 'label': 'Support Available'},
            {'value': '100%', 'label': 'Quality Assurance'},
            {'value': '50+', 'label': 'Technologies'},
        ],
        'about_details': [
            {
                'section': section,
                'year': (
                    section.data.get('year', '')
                    if isinstance(section.data, dict)
                    else ''
                ),
                'items': [
                    {
                        'title': str(item.get('name') or item.get('title') or item.get('label') or ''),
                        'body': str(item.get('description') or item.get('text') or ''),
                    }
                    for item in (
                        section.data.get('items', [])
                        if isinstance(section.data, dict)
                        else []
                    )
                    if isinstance(item, dict)
                ],
            }
            for section in detail_sections
        ],
        'why_sections': feature_sections,
    }


def home(request):
    is_contact_submission = (
        request.method == 'POST' and 'contact_form' in request.POST
    )
    captcha_question, captcha_answer = contact_captcha_for_request(
        request,
        force_new=request.method != 'POST',
    )
    contact_form = ContactInquiryForm(
        request.POST if is_contact_submission else None,
        captcha_answer=captcha_answer,
    )
    if is_contact_submission and contact_form.is_valid():
        contact_form.save()
        request.session.pop('contact_captcha_answer', None)
        request.session.pop('contact_captcha_question', None)
        return redirect(f'{reverse("home")}?submitted=1#home-contact')

    ctx = global_context(request)
    sections = list(AboutSection.objects.filter(active=True))
    section_context = about_sections_context(sections)
    home_page = HomePage.objects.first()
    ctx.update({
        'contact_form': contact_form,
        'contact_form_action': f'{reverse("home")}#home-contact',
        'contact_captcha_refresh_url': (
            f'{reverse("home")}?refresh_captcha=1#home-contact'
        ),
        'contact_submitted': request.GET.get('submitted') == '1',
        'captcha_question': captcha_question,
        'home_contact_section': {
            'description': '',
            'config': {
                'hide_desktop': False,
                'hide_tablet': False,
                'hide_mobile': False,
                'animation': 'none',
                'animation_duration': 600,
                'animation_delay': 0,
                'stagger': 100,
                'padding_top': None,
                'padding_bottom': None,
                'background': '#ffffff',
                'text_color': '#172033',
                'background_image_url': '',
                'overlay_opacity': 0,
            },
        },
        'home': home_page,
        'home_copy': home_page or HomePage(),
        **section_context,
        'hero_slides': HomeHeroSlide.objects.filter(
            home=home_page,
            active=True,
        ).only(
            'heading', 'subtitle', 'description', 'image', 'primary_cta_text',
            'primary_cta_url', 'secondary_cta_text', 'secondary_cta_url',
            'secondary_cta_background_color', 'secondary_cta_text_color', 'order',
        ) if home_page else HomeHeroSlide.objects.none(),
        'services': Service.objects.filter(status='published').only('title', 'slug', 'short_description', 'cover_image', 'icon_image', 'icon', 'card_visual', 'features')[:6],
        'products': Product.objects.filter(status='published').only(
            'name', 'slug', 'short_description', 'cover_image', 'icon_image', 'logo',
            'card_visual', 'features', 'technologies', 'category',
        ).prefetch_related('images')[:6],
        'team': TeamMember.objects.filter(active=True).only('name', 'designation', 'biography', 'profile_image')[:4],
        'articles': Article.objects.filter(
            status='published',
            published_at__lte=timezone.now(),
        ).filter(
            Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=timezone.now())
        ).select_related('category')[:3],
        'statistics': section_context['about_statistics'],
        'process_steps': [
            section for section in sections
            if section.section_type == 'process'
        ][:5],
    })
    return render(request, 'public/home.html', ctx)


def about_page(request):
    ctx = global_context(request)
    sections = list(AboutSection.objects.filter(active=True))
    ctx.update(about_sections_context(sections))
    ctx['sections'] = sections
    return render(request, 'public/about.html', ctx)


def content_list(request):
    ctx = global_context(request)
    qs = Article.objects.filter(status='published', published_at__lte=timezone.now()).filter(
        Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=timezone.now())
    )
    page = Paginator(qs, 9).get_page(request.GET.get('page'))
    ctx['articles'] = page
    ctx['search'] = request.GET.get('q', '')
    if ctx['search']:
        ctx['articles'] = Paginator(qs.filter(title__icontains=ctx['search']), 9).get_page(request.GET.get('page'))
    return render(request, 'public/content_list.html', ctx)


def content_detail(request, slug):
    ctx = global_context(request)
    article = get_object_or_404(
        Article.objects.filter(
            Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=timezone.now())
        ),
        slug=slug,
        status='published',
        published_at__lte=timezone.now(),
    )
    ctx['article'] = article
    return render(request, 'public/content_detail.html', ctx)


def robots(request):
    settings_row = SEOSettings.objects.first()
    content = settings_row.robots_txt if settings_row else 'User-agent: *\nAllow: /\n'
    return HttpResponse(content, content_type='text/plain')


def sitemap(request):
    pages = list(Page.objects.filter(
        status='published',
        indexable=True,
    ).filter(Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=timezone.now())))
    urls = [
        {'loc': request.build_absolute_uri('/'), 'lastmod': timezone.now()},
        {'loc': request.build_absolute_uri('/services/'), 'lastmod': timezone.now()},
        {'loc': request.build_absolute_uri('/products/'), 'lastmod': timezone.now()},
        {'loc': request.build_absolute_uri('/about/'), 'lastmod': timezone.now()},
        {'loc': request.build_absolute_uri('/team/'), 'lastmod': timezone.now()},
        {'loc': request.build_absolute_uri('/content/'), 'lastmod': timezone.now()},
    ]
    urls.extend({
        'loc': request.build_absolute_uri(page.url_path),
        'lastmod': page.updated_at,
    } for page in pages)
    xml = render_to_string('public/sitemap.xml', {'urls': urls})
    return HttpResponse(xml, content_type='application/xml')


def page_not_found(request, exception):
    return render(request, 'public/404.html', global_context(request), status=404)
