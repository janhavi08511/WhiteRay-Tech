from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST
import json
import re
from urllib.parse import urlsplit
from django.http import JsonResponse, Http404
from django.db import transaction, models
from django.utils import timezone
from django.conf import settings
from .models import Page, PageSection, SectionRevision, PageRedirect
from company_website.activity_logs.models import ActivityLog
from company_website.services.models import Service
from company_website.products.models import Product
from company_website.team.models import TeamMember
from company_website.content.models import Article
from company_website.home.views import global_context
from company_website.site_settings.forms import (
    ContactInquiryForm,
    contact_captcha_for_request,
)

FONT_FAMILIES = {'system', 'arial', 'georgia', 'verdana', 'monospace'}
ANIMATION_TYPES = {'none', 'fade', 'fade-up', 'fade-down', 'zoom', 'slide'}
HOVER_EFFECTS = {'none', 'lift', 'zoom', 'glow'}
IMAGE_POSITIONS = {'center', 'top', 'bottom', 'left', 'right'}
IMAGE_FITS = {'cover', 'contain'}
IMAGE_RATIOS = {'auto', '16-9', '4-3', '3-2', '1-1'}
SECTION_LAYOUTS = {'center', 'left', 'right', 'split', 'wide', 'grid'}


def _editor_int(value, field_name, default, minimum, maximum):
    if isinstance(value, bool) or isinstance(value, float) and not value.is_integer():
        raise ValueError(f'{field_name.replace("_", " ").title()} must be a whole number.')
    try:
        result = int(value if value not in (None, '') else default)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name.replace("_", " ").title()} must be a whole number.')
    if not minimum <= result <= maximum:
        raise ValueError(f'{field_name.replace("_", " ").title()} must be from {minimum} to {maximum}.')
    return result


def _optional_editor_int(value, field_name, minimum, maximum):
    if value in (None, ''):
        return None
    return _editor_int(value, field_name, None, minimum, maximum)


def _editor_bool(config, field_name, default=False):
    value = config.get(field_name, default)
    if not isinstance(value, bool):
        raise ValueError(f'{field_name.replace("_", " ").title()} must be true or false.')
    return value


def _editor_items(config):
    raw_items = config.get('items')
    if raw_items is None:
        raw_text = str(config.get('items_text', ''))
        if len(raw_text) > 20000:
            raise ValueError('Component items cannot exceed 20,000 characters.')
        raw_items = []
        for line_number, line in enumerate(raw_text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.split('|', 5)]
            parts += [''] * (6 - len(parts))
            raw_items.append({
                'title': parts[0],
                'description': parts[1],
                'image_url': parts[2],
                'url': parts[3],
                'label': parts[4],
                'value': parts[5],
                '_line': line_number,
            })
    if not isinstance(raw_items, list) or len(raw_items) > 30:
        raise ValueError('Component items must be a list with no more than 30 entries.')

    items = []
    for index, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            raise ValueError(f'Component item {index} must be an object.')
        items.append({
            'title': str(item.get('title', item.get('label', item.get('question', ''))))[:220],
            'description': str(item.get('description', item.get('answer', item.get('text', ''))))[:2000],
            'value': str(item.get('value', ''))[:80],
            'label': str(item.get('label', ''))[:220],
            'image_url': _safe_editor_url(item.get('image_url', '')),
            'url': _safe_editor_url(item.get('url', '')),
        })
    return items


def _normalize_section_config(raw_config, section_type=None):
    font_size = _optional_editor_int(raw_config.get('font_size'), 'font_size', 12, 72)
    layout = str(raw_config.get('layout', 'center'))
    alignment = str(raw_config.get('alignment', 'left'))
    font_family = str(raw_config.get('font_family', 'system'))
    animation = str(raw_config.get('animation', 'none'))
    hover_effect = str(raw_config.get('hover_effect', 'none'))
    image_position = str(raw_config.get('image_position', 'center'))
    image_fit = str(raw_config.get('image_fit', 'cover'))
    image_aspect_ratio = str(raw_config.get('image_aspect_ratio', 'auto'))
    slider_direction = str(raw_config.get('slider_direction', 'left'))

    if layout not in SECTION_LAYOUTS:
        raise ValueError('Choose a supported section layout.')
    if alignment not in ('left', 'center', 'right'):
        raise ValueError('Choose a supported text alignment.')
    if font_family not in FONT_FAMILIES:
        raise ValueError('Choose a supported font family.')
    if animation not in ANIMATION_TYPES:
        raise ValueError('Choose a supported animation.')
    if hover_effect not in HOVER_EFFECTS:
        raise ValueError('Choose a supported hover effect.')
    if image_position not in IMAGE_POSITIONS:
        raise ValueError('Choose a supported image position.')
    if image_fit not in IMAGE_FITS:
        raise ValueError('Choose cover or contain for image fit.')
    if image_aspect_ratio not in IMAGE_RATIOS:
        raise ValueError('Choose a supported image aspect ratio.')
    if slider_direction not in ('left', 'right'):
        raise ValueError('Choose left or right for slider direction.')

    overlay_default = 35 if section_type == 'hero' and raw_config.get('background_image_url') else 0
    overlay_opacity = _editor_int(raw_config.get('overlay_opacity'), 'overlay_opacity', overlay_default, 0, 90)
    image_zoom = _editor_int(raw_config.get('image_zoom'), 'image_zoom', 105, 100, 125)
    return {
        'layout': layout,
        'background': _safe_color(raw_config.get('background', ''), '#ffffff'),
        'text_color': _safe_color(raw_config.get('text_color', ''), '#172033'),
        'font_family': font_family,
        'bold': _editor_bool(raw_config, 'bold'),
        'italic': _editor_bool(raw_config, 'italic'),
        'alignment': alignment,
        'button_text': str(raw_config.get('button_text', ''))[:80],
        'button_url': _safe_editor_url(raw_config.get('button_url', '')),
        'button_visible': _editor_bool(raw_config, 'button_visible', True),
        'image_url': _safe_editor_url(raw_config.get('image_url', '')),
        'image_alt': str(raw_config.get('image_alt', ''))[:255],
        'hover_image_url': _safe_editor_url(raw_config.get('hover_image_url', '')),
        'background_image_url': _safe_editor_url(raw_config.get('background_image_url', '')),
        'video_url': _safe_video_url(raw_config.get('video_url', '')),
        'font_size': font_size,
        'image_position': image_position,
        'image_fit': image_fit,
        'image_aspect_ratio': image_aspect_ratio,
        'overlay_color': _safe_color(raw_config.get('overlay_color', ''), '#071b3a'),
        'overlay_opacity': overlay_opacity,
        'overlay_opacity_css': f'{overlay_opacity / 100:.2f}',
        'image_zoom_css': f'{image_zoom / 100:.2f}',
        'padding_top': _optional_editor_int(raw_config.get('padding_top'), 'padding_top', 0, 200),
        'padding_bottom': _optional_editor_int(raw_config.get('padding_bottom'), 'padding_bottom', 0, 200),
        'hide_desktop': _editor_bool(raw_config, 'hide_desktop'),
        'hide_tablet': _editor_bool(raw_config, 'hide_tablet'),
        'hide_mobile': _editor_bool(raw_config, 'hide_mobile'),
        'animation': animation,
        'animation_duration': _editor_int(raw_config.get('animation_duration'), 'animation_duration', 450, 100, 3000),
        'animation_delay': _editor_int(raw_config.get('animation_delay'), 'animation_delay', 0, 0, 2000),
        'stagger': _editor_int(raw_config.get('stagger'), 'stagger', 0, 0, 500),
        'hover_effect': hover_effect,
        'image_zoom': image_zoom,
        'slider_autoplay': _editor_bool(raw_config, 'slider_autoplay', True),
        'slider_interval': _editor_int(raw_config.get('slider_interval'), 'slider_interval', 6000, 2000, 15000),
        'slider_direction': slider_direction,
        'slider_transition_speed': _editor_int(raw_config.get('slider_transition_speed'), 'slider_transition_speed', 500, 100, 2000),
        'items': _editor_items(raw_config),
    }


def _safe_video_url(value):
    value = _safe_editor_url(value)
    if not value:
        return ''
    parsed = urlsplit(value)
    hostname = (parsed.hostname or '').lower()
    if hostname in ('youtube.com', 'www.youtube.com'):
        match = re.fullmatch(r'/embed/([A-Za-z0-9_-]{6,20})/?', parsed.path)
        if match:
            return f'https://www.youtube-nocookie.com/embed/{match.group(1)}'
    if hostname == 'youtu.be':
        match = re.fullmatch(r'/([A-Za-z0-9_-]{6,20})/?', parsed.path)
        if match:
            return f'https://www.youtube-nocookie.com/embed/{match.group(1)}'
    if hostname == 'player.vimeo.com':
        match = re.fullmatch(r'/video/([0-9]{5,15})/?', parsed.path)
        if match:
            return f'https://player.vimeo.com/video/{match.group(1)}'
    raise ValueError('Use a YouTube or Vimeo embed URL for video sections.')


def section_context(page, snapshot, fallback=True):
    if snapshot:
        safe_sections = []
        for raw_section in snapshot:
            if not isinstance(raw_section, dict) or not raw_section.get('enabled', True):
                continue
            section = dict(raw_section)
            section.setdefault('section_type', section.get('type', 'text'))
            raw_config = section.get('config')
            if not isinstance(raw_config, dict):
                raw_config = {}
            try:
                section['image_url'] = _safe_editor_url(section.get('image_url', ''))
                raw_config = _normalize_section_config(raw_config, section.get('type', section.get('section_type')))
            except (TypeError, ValueError):
                section['image_url'] = ''
                raw_config = _normalize_section_config({})
            section['config'] = raw_config
            safe_sections.append(section)
        return safe_sections
    if not fallback:
        return []
    result = []
    for section in page.sections.filter(enabled=True):
        image_url = section.image.url if section.image else ''
        config = section.config if isinstance(section.config, dict) else {}
        try:
            config = _normalize_section_config(config, section.section_type)
        except (TypeError, ValueError):
            config = _normalize_section_config({})
        result.append({
            'type': section.section_type,
            'section_type': section.section_type,
            'heading': section.heading,
            'subtitle': section.subtitle,
            'description': section.description,
            'enabled': section.enabled,
            'image_url': image_url,
            'config': config,
        })
    return result


def _safe_editor_url(value):
    value = str(value or '').strip()
    if not value:
        return ''
    if any(ord(char) < 32 for char in value):
        raise ValueError('URLs cannot contain control characters.')
    if value.startswith('/') and not value.startswith('//') and '\\' not in value:
        return value
    parsed = urlsplit(value)
    if parsed.scheme == 'https' and parsed.netloc and not parsed.username and not parsed.password:
        return value
    raise ValueError('URLs must be local paths or HTTPS URLs.')


def _safe_color(value, fallback=''):
    value = str(value or '').strip()
    if not value:
        return fallback
    if re.fullmatch(r'#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?(?:[0-9a-fA-F]{2})?', value):
        return value
    raise ValueError('Colors must use hexadecimal notation.')


def public_page(request, url_path):
    path = '/' + url_path.strip('/') + '/'
    redirect_row = PageRedirect.objects.filter(old_path=path).first()
    if redirect_row:
        return redirect(redirect_row.target_url, permanent=True)
    page = get_object_or_404(
        Page.objects.filter(
            status='published'
        ).filter(
            models.Q(scheduled_at__isnull=True) | models.Q(scheduled_at__lte=timezone.now())
        ),
        url_path=path,
    )
    published_snapshot = page.published_config.get('sections')
    sections = section_context(
        page,
        published_snapshot or [],
        fallback='sections' not in page.published_config,
    )
    context = global_context(request)
    context.update({
        'page': page,
        'sections': sections,
        'services': Service.objects.filter(status='published')[:6],
        'products': Product.objects.filter(status='published')[:6],
        'team': TeamMember.objects.filter(active=True)[:6],
        'articles': Article.objects.filter(status='published', published_at__lte=timezone.now())[:6],
    })
    if page.page_type == 'contact':
        captcha_question, captcha_answer = contact_captcha_for_request(
            request,
            force_new=request.method != 'POST',
        )
        form = ContactInquiryForm(
            request.POST if request.method == 'POST' else None,
            captcha_answer=captcha_answer,
        )
        if request.method == 'POST' and form.is_valid():
            form.save()
            request.session.pop('contact_captcha_answer', None)
            request.session.pop('contact_captcha_question', None)
            messages.success(request, 'Your inquiry was saved for follow-up. No email was sent.')
            return redirect(f'{page.url_path}?submitted=1')
        context['contact_form'] = form
        context['captcha_question'] = captcha_question
    return render(request, 'public/dynamic_page.html', context)


@login_required
def preview_page(request, slug):
    page = get_object_or_404(Page, slug=slug)
    if not settings.CMS_ADMIN_PASSWORD or not request.user.is_active or not request.user.is_superuser or request.user.username != settings.CMS_ADMIN_USERNAME:
        raise Http404
    sections = section_context(
        page,
        page.draft_config.get('sections', []),
        fallback='sections' not in page.draft_config,
    )
    context = global_context(request)
    context.update({
        'page': page,
        'sections': sections,
        'draft_preview': True,
        'services': Service.objects.filter(status='published')[:6],
        'products': Product.objects.filter(status='published')[:6],
        'team': TeamMember.objects.filter(active=True)[:6],
        'articles': Article.objects.filter(
            status='published',
            published_at__lte=timezone.now(),
        )[:6],
    })
    return render(request, 'public/dynamic_page.html', context)


@login_required
@require_POST
@transaction.atomic
def save_and_publish(request, slug):
    page = get_object_or_404(Page, slug=slug)
    if not settings.CMS_ADMIN_PASSWORD or not request.user.is_active or not request.user.is_superuser or request.user.username != settings.CMS_ADMIN_USERNAME:
        raise Http404
    snapshot = page.draft_config or {'sections': []}
    SectionRevision.objects.create(
        page=page, snapshot=snapshot, created_by=request.user,
        note='Published from page builder endpoint',
    )
    page.published_config = snapshot
    page.status = 'published'
    page.save()
    return JsonResponse({'ok': True})


@login_required
@require_POST
@transaction.atomic
def save_section_draft(request, pk):
    page = get_object_or_404(Page, pk=pk)
    if not settings.CMS_ADMIN_PASSWORD or not request.user.is_active or not request.user.is_superuser or request.user.username != settings.CMS_ADMIN_USERNAME:
        raise Http404
    try:
        if len(request.body) > 1024 * 1024:
            raise ValueError('Draft payload exceeds the 1 MB limit.')
        payload = json.loads(request.body or '{}')
        if not isinstance(payload, dict):
            raise ValueError('Draft payload must be a JSON object.')
        sections = payload.get('sections', [])
        if not isinstance(sections, list) or len(sections) > 50:
            raise ValueError('Sections must be a list with no more than 50 items.')
    except (json.JSONDecodeError, ValueError) as exc:
        return JsonResponse({'ok': False, 'error': str(exc)}, status=400)

    allowed_types = {choice[0] for choice in PageSection.SECTION_TYPES}
    snapshot_sections = []
    normalized = []
    for section in sections:
        if not isinstance(section, dict):
            return JsonResponse({'ok': False, 'error': 'Each section must be an object.'}, status=400)
        section_type = section.get('type', 'text')
        if not isinstance(section_type, str) or section_type not in allowed_types:
            return JsonResponse({'ok': False, 'error': 'Unknown section component.'}, status=400)
        raw_config = section.get('config', {})
        if not isinstance(raw_config, dict):
            return JsonResponse({'ok': False, 'error': 'Section config must be an object.'}, status=400)
        try:
            config = _normalize_section_config(raw_config, section_type)
            enabled = section.get('enabled', True)
            if not isinstance(enabled, bool):
                raise ValueError('Section visibility must be true or false.')
        except (ValueError, TypeError) as exc:
            return JsonResponse({'ok': False, 'error': str(exc)}, status=400)
        data = {
            'type': section_type,
            'section_type': section_type,
            'heading': str(section.get('heading', ''))[:220],
            'subtitle': str(section.get('subtitle', ''))[:300],
            'description': str(section.get('description', ''))[:10000],
            'enabled': enabled,
            'config': config,
        }
        normalized.append((data, config))
        snapshot_sections.append(data)

    if page.status == 'published' and 'sections' not in page.published_config:
        page.published_config = {
            'sections': section_context(page, []),
        }
    PageSection.objects.filter(page=page).delete()
    for order, (data, config) in enumerate(normalized):
        PageSection.objects.create(
            page=page,
            section_type=data['type'],
            heading=data['heading'],
            subtitle=data['subtitle'],
            description=data['description'],
            enabled=data['enabled'],
            order=order,
            config=config,
        )
    snapshot = {'sections': snapshot_sections}
    page.draft_config = snapshot
    fields_to_update = ['draft_config', 'updated_at']
    if page.status == 'published' and 'sections' in page.published_config:
        fields_to_update.append('published_config')
    page.save(update_fields=fields_to_update)
    SectionRevision.objects.create(
        page=page,
        snapshot=snapshot,
        created_by=request.user,
        note='Visual Studio autosave',
    )
    ActivityLog.objects.create(
        user=request.user,
        action='updated',
        object_type='Page',
        object_id=str(page.pk),
        description='Visual Studio draft saved',
    )
    return JsonResponse({'ok': True, 'revision_saved': True})
