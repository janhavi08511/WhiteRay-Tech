from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django import forms
from django.db import models, transaction
from django.db.models import Max
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models.fields.files import FieldFile
from django.http import JsonResponse
from datetime import date, datetime
from decimal import Decimal
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.utils.text import slugify
from django.views.decorators.clickjacking import xframe_options_sameorigin
from cloudinary.exceptions import NotAllowed as CloudinaryNotAllowed
import ast
import json
import os
from django.conf import settings
from urllib import request as urllib_request
from urllib.error import HTTPError, URLError

from .models import (
    DashboardNotice,
    DeploymentRecord,
    ManagedContentDraft,
    ManagedContentRevision,
)
from company_website.services.models import Service
from company_website.products.models import Product
from company_website.team.models import TeamMember
from company_website.content.models import Article
from company_website.home.views import about_sections_context, global_context
from company_website.page_builder.views import section_context
from company_website.activity_logs.models import ActivityLog
from company_website.accounts.models import CustomUser
from company_website.page_builder.models import Page, PageRedirect, PageSection, SectionRevision
from company_website.navigation.models import NavigationItem
from company_website.home.models import ClientPartner, HomeHeroSlide, HomePage
from company_website.about.models import AboutSection
from company_website.theme.models import ThemeSettings
from company_website.media_manager.models import MediaAsset
from company_website.seo.models import SEOSettings
from company_website.site_settings.models import AnimatedSiteIcon, ContactInquiry, SiteSettings
from company_website.site_settings.icon_catalog import (
    DEFAULT_ICON_OVERRIDES,
    ICON_CHOICES,
    SERVICE_ICON_CHOICES,
    resolve_icon_overrides,
)
from company_website.site_settings.forms import (
    ContactManagerForm,
    ContactInquiryForm,
    IconPickerSelect,
    SiteSettingsForm,
    contact_captcha_for_request,
    icon_choices_for_value,
)

IMAGE_DISPLAY_FIELDS = [
    'image_preset', 'image_fit', 'image_aspect_ratio',
    'image_horizontal_alignment', 'image_vertical_alignment',
    'image_position_x', 'image_position_y', 'image_width', 'image_height',
    'image_border_radius', 'image_background_color',
]


class ImageDisplayManagerForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in IMAGE_DISPLAY_FIELDS:
            if field_name in self.fields:
                self.fields[field_name].required = False

    def clean(self):
        cleaned_data = super().clean()
        choice_fields = {
            'image_preset', 'image_fit', 'image_aspect_ratio',
            'image_horizontal_alignment', 'image_vertical_alignment',
        }
        for field_name in IMAGE_DISPLAY_FIELDS:
            if field_name not in self.fields:
                continue
            field = self._meta.model._meta.get_field(field_name)
            if field_name not in self.data or (
                field_name in choice_fields and not cleaned_data.get(field_name)
            ):
                if self.instance.pk:
                    cleaned_data[field_name] = getattr(self.instance, field_name)
                else:
                    cleaned_data[field_name] = field.get_default()
        return cleaned_data


def admin_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard_home')
    if request.method == 'POST':
        ip = request.META.get('REMOTE_ADDR', 'unknown')
        key = f'admin_login_attempts:{ip}'
        attempts = cache.get(key, 0)
        if attempts >= 5:
            messages.error(request, 'Too many failed attempts. Try again later.')
            return render(request, 'auth/login.html')
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if (
            user
            and user.is_active
            and user.is_superuser
            and username == settings.CMS_ADMIN_USERNAME
            and settings.CMS_ADMIN_PASSWORD
        ):
            login(request, user)
            cache.delete(key)
            return redirect('dashboard_home')
        cache.set(key, attempts + 1, 300)
        messages.error(request, 'Invalid username or password.')
    return render(request, 'auth/login.html')


@login_required
def admin_logout(request):
    logout(request)
    return redirect('admin_login')


@login_required
def dashboard_home(request):
    if not can_manage(request):
        raise Http404
    context = {
        'service_count': Service.objects.count(),
        'product_count': Product.objects.count(),
        'team_count': TeamMember.objects.filter(active=True).count(),
        'published_count': Article.objects.filter(status='published').count(),
        'draft_count': Article.objects.filter(status='draft').count(),
        'activities': ActivityLog.objects.select_related('user')[:8],
    }
    return render(request, 'dashboard/home.html', context)


@login_required
def contact_manager(request):
    if not can_manage(request):
        raise Http404

    site = SiteSettings.objects.order_by('pk').first() or SiteSettings()
    if request.method == 'POST':
        form = ContactManagerForm(request.POST, instance=site)
        if form.is_valid():
            action = 'updated' if site.pk else 'created'
            site = form.save()
            ActivityLog.objects.create(
                user=request.user,
                action=action,
                object_type='SiteSettings',
                object_id=str(site.pk),
                description='Updated contact page content',
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            messages.success(request, 'Contact page content saved.')
            return redirect('contact_manager')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = ContactManagerForm(instance=site)

    field_groups = [
        {
            'title': 'Page introduction',
            'fields': [
                form['contact_page_hero_visible'],
                form['contact_page_eyebrow'],
                form['contact_page_heading'],
                form['contact_page_heading_accent'],
                form['contact_page_description'],
            ],
        },
        {
            'title': 'Contact information',
            'fields': [
                form['contact_information_heading'],
                form['contact_email'],
                form['phone_number'],
                form['office_address'],
                form['contact_phone_label'],
                form['contact_email_label'],
                form['contact_location_label'],
                form['contact_hours_label'],
                form['contact_hours_details'],
                form['contact_map_visible'],
                form['contact_map_embed_url'],
            ],
        },
        {
            'title': 'Message form',
            'fields': [
                form['contact_message_heading'],
                form['contact_captcha_label'],
                form['contact_submit_button_text'],
            ],
        },
    ]
    return render(request, 'dashboard/contact_manager.html', {
        'form': form,
        'field_groups': field_groups,
    })


CRUD_MODELS = {
    'animated_icons': (AnimatedSiteIcon, ['placement', 'file', 'attribution_text', 'attribution_url', 'active']),
    'services': (Service, ['title','slug','short_description','description','icon','icon_image','cover_image','card_visual','technologies','features','benefits','seo_title','seo_description','order','featured']),
    'products': (Product, ['name','slug','logo','icon_image','cover_image','card_visual','short_description','description','features','technologies','category','pricing','demo_url','documentation_url','seo_title','seo_description','featured','order']),
    'team': (TeamMember, ['name','profile_image','designation','department','biography','skills','linkedin_url','github_url','email','order', *IMAGE_DISPLAY_FIELDS]),
    'content': (Article, ['title','slug','author_display_name','category','tags','featured_image','excerpt','body','scheduled_at','seo_title','seo_description','focus_keyword']),
    'home': (HomePage, ['hero_heading','hero_subtitle','hero_image','hero_background_image','primary_cta_text','primary_cta_url','secondary_cta_text','secondary_cta_url','introduction','featured_services','featured_products','featured_about','featured_team','products_section_eyebrow','products_section_heading','products_section_description','products_section_button_text','hero_slider_autoplay','hero_slider_interval','hero_slider_transition_speed','hero_slider_statistics','hero_slider_direction']),
    'home_slides': (HomeHeroSlide, [
        'home', 'heading', 'subtitle', 'description', 'image',
        'primary_cta_text', 'primary_cta_url', 'secondary_cta_text',
        'secondary_cta_url', 'secondary_cta_background_color',
        'secondary_cta_text_color', 'order',
    ]),
    'relationships': (ClientPartner, ['kind','name','logo','logo_url','description','tags','order','active']),
    'about': (AboutSection, ['title','section_type','content','image','data','order']),
    'theme': (ThemeSettings, ['primary_color','secondary_color','accent_color','background_color','text_color','font_family','button_radius','active']),
    'media': (MediaAsset, ['file','name','alt_text']),
    'navigation': (NavigationItem, ['label','url','parent','order','new_window']),
    'seo': (SEOSettings, ['title_suffix','default_description','default_keywords','og_image','robots_txt','page_metadata']),
    'settings': (SiteSettings, [
        'company_name', 'tagline', 'logo', 'alternative_logo', 'favicon',
        'logo_alt_text', 'company_name_image', 'company_name_image_alt_text',
        'logo_width', 'logo_height', 'logo_max_width',
        'logo_tablet_width', 'logo_tablet_height', 'logo_mobile_width',
        'logo_mobile_height', 'logo_alignment', 'logo_vertical_alignment',
        'logo_fit', 'logo_display_mode', 'logo_spacing',
        'logo_header_background', 'footer_logo_width', 'footer_logo_height',
        'footer_logo_background', 'header_padding',
        'icon_overrides', 'header_notice',
        'header_cta_text', 'header_cta_url', 'footer_text',
        'footer_description_visible', 'social_links',
        'footer_explore_heading', 'footer_services_heading',
        'footer_projects_heading', 'footer_contact_heading', 'footer_company_links',
        'footer_service_links', 'footer_product_links', 'footer_location_text',
        'footer_privacy_label', 'footer_privacy_url', 'footer_terms_label',
        'footer_terms_url', 'footer_copyright_text', 'website_description',
        'home_cta_visible', 'home_cta_eyebrow', 'home_cta_heading',
        'home_cta_description', 'home_cta_button_text', 'home_cta_button_url',
        'product_page_hero_visible', 'product_page_eyebrow',
        'product_page_heading', 'product_page_description',
        'product_card_category_fallback', 'product_card_action_text',
        'product_detail_category_label', 'product_detail_features_heading',
        'product_detail_technologies_heading', 'product_detail_demo_button_text',
        'product_detail_documentation_button_text', 'product_cta_visible',
        'product_cta_eyebrow', 'product_cta_heading', 'product_cta_description',
        'product_cta_button_text', 'product_cta_button_url',
        'services_page_hero_visible', 'services_page_eyebrow',
        'services_page_heading', 'services_page_description',
        'services_process_visible', 'services_process_eyebrow',
        'services_process_heading', 'services_process_description',
        'about_page_hero_visible', 'about_page_eyebrow', 'about_page_heading',
        'about_page_description', 'about_trust_section_visible',
        'about_partner_heading', 'about_partner_since', 'about_partner_description',
        'about_highlights', 'about_page_cta_visible', 'about_page_cta_text',
        'about_page_cta_url', 'team_page_hero_visible', 'team_page_eyebrow',
        'team_page_heading', 'team_page_description', 'team_page_cta_text',
        'team_page_cta_url', 'team_section_visible', 'team_section_eyebrow',
        'team_section_heading', 'team_section_description',
        'team_section_button_text',
    ]),
    'inquiries': (ContactInquiry, ['name','email','phone','company','service_interest','message','consent','status']),
}


class HomePageManagerForm(forms.ModelForm):
    hero_slider_statistics = forms.CharField(
        required=False,
        label='Hero statistic cards',
        help_text='One card per line, formatted as: value | label. Example: 50+ | Happy Clients. Add up to 6 cards; leave blank to hide them.',
        widget=forms.Textarea(attrs={'rows': 5, 'placeholder': '50+ | Projects Completed\n50+ | Happy Clients\n100+ | Man Experience'}),
    )

    class Meta:
        model = HomePage
        fields = CRUD_MODELS['home'][1]
        widgets = {
            'products_section_description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound:
            return
        raw_items = self.initial.get('hero_slider_statistics')
        if raw_items is None and self.instance and self.instance.pk:
            raw_items = self.instance.hero_slider_statistics
        if isinstance(raw_items, list):
            self.initial['hero_slider_statistics'] = '\n'.join(
                f"{item.get('value', '')} | {item.get('label', '')}"
                for item in raw_items
                if isinstance(item, dict)
            )

    def clean_hero_slider_statistics(self):
        text = self.cleaned_data['hero_slider_statistics']
        items = []
        for line_number, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            if '|' not in line:
                raise forms.ValidationError(
                    f'Line {line_number} must use the format “value | label”.'
                )
            value, label = (part.strip() for part in line.split('|', 1))
            if not value or not label:
                raise forms.ValidationError(
                    f'Line {line_number} needs both a value and a label.'
                )
            if len(value) > 40 or len(label) > 80:
                raise forms.ValidationError(
                    f'Line {line_number}: values may be up to 40 characters and labels up to 80.'
                )
            items.append({'value': value, 'label': label})
        if len(items) > 6:
            raise forms.ValidationError('Add no more than 6 statistic cards.')
        return items


class HomeHeroSlideManagerForm(forms.ModelForm):
    class Meta:
        model = HomeHeroSlide
        fields = CRUD_MODELS['home_slides'][1]
        labels = {
            'subtitle': 'Badge text',
            'heading': 'Slide heading',
            'description': 'Slide description',
            'image': 'Background image',
            'primary_cta_text': 'Primary button text',
            'primary_cta_url': 'Primary button link',
            'secondary_cta_text': 'Secondary button text',
            'secondary_cta_url': 'Secondary button link',
            'secondary_cta_background_color': 'Second button background color',
            'secondary_cta_text_color': 'Second button text color',
        }
        help_texts = {
            'subtitle': 'Short uppercase label displayed above the heading.',
            'image': 'Use a wide 16:9 image for the full-width animated slide background.',
            'order': 'Slides appear in ascending order.',
        }
        widgets = {
            'secondary_cta_background_color': forms.TextInput(attrs={'type': 'color'}),
            'secondary_cta_text_color': forms.TextInput(attrs={'type': 'color'}),
        }

    def clean_secondary_cta_background_color(self):
        return self.cleaned_data['secondary_cta_background_color'] or '#0b1730'

    def clean_secondary_cta_text_color(self):
        return self.cleaned_data['secondary_cta_text_color'] or '#67e8f9'


class ServiceManagerForm(forms.ModelForm):
    technologies = forms.CharField(
        required=False,
        label='Technologies',
        help_text=(
            'Enter one item per line or comma-separated (e.g. Python, TensorFlow). JSON arrays '
            'such as ["Python", "TensorFlow"] and quoted brace lists are also accepted. '
            'Saved as a list of strings.'
        ),
        widget=forms.Textarea(attrs={
            'rows': 5,
            'placeholder': 'Python\nTensorFlow\nMachine Learning',
        }),
    )
    icon = forms.ChoiceField(
        label='Service icon',
        choices=SERVICE_ICON_CHOICES,
        required=False,
        widget=IconPickerSelect(),
    )

    class Meta:
        model = Service
        fields = CRUD_MODELS['services'][1]
        help_texts = {
            'features': 'Enter a JSON array of text strings, e.g. ["Feature one", "Feature two"].',
            'benefits': (
                'Enter a JSON array of strings or objects with "title" and "description" keys.'
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            technologies = self.initial.get('technologies')
            if technologies is None and self.instance and self.instance.pk:
                technologies = self.instance.technologies
            if isinstance(technologies, dict):
                technologies = technologies.get('technologies')
            if isinstance(technologies, list) and all(
                isinstance(item, str) for item in technologies
            ):
                self.initial['technologies'] = '\n'.join(technologies)
            benefits = self.initial.get('benefits')
            if benefits is None and self.instance and self.instance.pk:
                benefits = self.instance.benefits
            if isinstance(benefits, dict) and isinstance(benefits.get('benefits'), list):
                self.initial['benefits'] = benefits['benefits']
        current_icon = self.initial.get('icon') or getattr(self.instance, 'icon', '')
        self.fields['icon'].choices = icon_choices_for_value(
            current_icon,
            SERVICE_ICON_CHOICES,
        )

    def clean_technologies(self):
        text = self.cleaned_data['technologies'].strip()
        if not text:
            return []

        if text.startswith('[') and text.endswith(']'):
            try:
                values = json.loads(text)
            except json.JSONDecodeError as error:
                raise forms.ValidationError(
                    'Enter one technology per line, comma-separated text, or a valid JSON array of strings.'
                ) from error
            if not isinstance(values, list) or not all(
                isinstance(value, str) for value in values
            ):
                raise forms.ValidationError('A JSON array must contain only text values.')
        elif text.startswith('{') and text.endswith('}'):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                try:
                    parsed = ast.literal_eval(text)
                except (SyntaxError, ValueError):
                    parsed = None
            if isinstance(parsed, dict) and isinstance(parsed.get('technologies'), list):
                values = parsed['technologies']
            else:
                try:
                    values = json.loads(f'[{text[1:-1]}]')
                except json.JSONDecodeError as error:
                    raise forms.ValidationError(
                        'Enter a JSON array, a comma-separated list, or a quoted brace list of technologies.'
                    ) from error
            if not isinstance(values, list) or not all(
                isinstance(value, str) for value in values
            ):
                raise forms.ValidationError('Technology lists must contain only text values.')
        else:
            values = [
                value.strip().strip('"').strip("'")
                for line in text.splitlines()
                for value in line.split(',')
            ]

        return [value.strip() for value in values if value.strip()]

    def clean_benefits(self):
        benefits = self.cleaned_data['benefits']
        if isinstance(benefits, dict) and isinstance(benefits.get('benefits'), list):
            return benefits['benefits']
        return benefits


class AboutSectionManagerForm(forms.ModelForm):
    icon_picker = forms.ChoiceField(
        label='Feature icon',
        choices=ICON_CHOICES,
        required=False,
        widget=IconPickerSelect(),
    )

    class Meta:
        model = AboutSection
        fields = CRUD_MODELS['about'][1]
        widgets = {
            'content': forms.Textarea(attrs={'rows': 5}),
            'data': forms.Textarea(attrs={'rows': 10, 'spellcheck': 'false'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        section_data = self.initial.get('data')
        if section_data is None and self.instance and self.instance.pk:
            section_data = self.instance.data
        section_type = (
            self.data.get('section_type')
            if self.is_bound
            else getattr(self.instance, 'section_type', '')
        )
        if section_type == 'process':
            site = SiteSettings.objects.order_by('pk').first()
            stored_icons = resolve_icon_overrides(
                site.icon_overrides if site else DEFAULT_ICON_OVERRIDES
            )
            try:
                order_number = int(
                    self.data.get('order')
                    if self.is_bound
                    else getattr(self.instance, 'order', 0)
                )
            except (TypeError, ValueError):
                order_number = 0
            icon_index = order_number - 21 if 21 <= order_number <= 25 else order_number
            icon_index = max(0, min(icon_index, 4))
            process_icon_keys = [
                'process_one',
                'process_two',
                'process_three',
                'process_four',
                'process_five',
            ]
            default_icon = stored_icons[process_icon_keys[icon_index]]
            current_icon = (
                section_data.get('icon', default_icon)
                if isinstance(section_data, dict)
                else default_icon
            )
            self.fields['icon_picker'].label = 'Process step icon'
        elif isinstance(section_data, dict):
            current_icon = section_data.get('icon', '✦')
            self.fields['icon_picker'].choices = icon_choices_for_value(current_icon)
            self.initial['icon_picker'] = current_icon
        if section_type == 'process':
            self.fields['icon_picker'].choices = icon_choices_for_value(current_icon)
            self.initial['icon_picker'] = current_icon
            self.fields['data'].help_text = (
                'Edit this step title and description here. Select its icon above, or upload an animated '
                'Flaticon GIF for this numbered step in Animated Icons.'
            )
        else:
            self.fields['data'].help_text = (
                'Optional JSON used by the public page. Choose the feature icon above. Statistics sections use '
                '{"items":[{"value":"99%","label":"Client satisfaction"}]}; '
                'other section-specific items can remain here.'
            )

    def clean_data(self):
        return self.cleaned_data.get('data') or {}

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('section_type') in {'why_choose', 'process'}:
            data = cleaned_data.get('data') or {}
            data['icon'] = cleaned_data.get('icon_picker') or data.get('icon', '✦')
            cleaned_data['data'] = data
        return cleaned_data


def can_manage(request):
    return (
        bool(settings.CMS_ADMIN_PASSWORD)
        and request.user.is_authenticated
        and request.user.is_active
        and request.user.is_superuser
        and request.user.username == settings.CMS_ADMIN_USERNAME
    )


def can_view_settings(request):
    return can_manage(request)


def can_publish(request):
    return can_manage(request)


DRAFT_MODULES = {
    'services', 'products', 'team', 'content', 'about', 'home',
    'home_slides', 'settings', 'navigation', 'seo',
}

PUBLICATION_FIELDS = {
    'services': ('status', 'published'),
    'products': ('status', 'published'),
    'content': ('status', 'published'),
    'team': ('active', True),
    'about': ('active', True),
    'home_slides': ('active', True),
    'navigation': ('active', True),
}


def _json_safe(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _serialize_instance(module, obj):
    _, field_names = CRUD_MODELS[module]
    payload = {}
    for field_name in field_names:
        field = obj._meta.get_field(field_name)
        if field.many_to_many:
            value = list(getattr(obj, field_name).values_list('pk', flat=True))
        elif field.is_relation:
            value = getattr(obj, field.attname)
        else:
            value = field.value_from_object(obj)
            if isinstance(field, models.FileField):
                value = value.name if value else ''
        payload[field_name] = _json_safe(value)
    return payload


def _record_manager_revision(draft, user, note='', payload=None, is_deleted=None):
    ManagedContentRevision.objects.create(
        draft=draft,
        snapshot={
            'payload': _json_safe(draft.payload if payload is None else payload),
            'is_deleted': draft.is_deleted if is_deleted is None else is_deleted,
        },
        created_by=user,
        note=note,
    )


def _get_or_create_manager_draft(module, obj, user):
    object_id = str(obj.pk) if obj and obj.pk else ''
    if object_id:
        draft = ManagedContentDraft.objects.filter(
            module=module,
            object_id=object_id,
        ).first()
        if draft:
            if not draft.revisions.exists():
                draft.payload = _serialize_instance(module, obj)
                draft.is_deleted = False
                _record_manager_revision(draft, user, 'Published baseline')
            return draft
    draft = ManagedContentDraft(
        module=module,
        object_id=object_id,
        payload=_serialize_instance(module, obj) if object_id else {},
        created_by=user,
        updated_by=user,
    )
    draft.save()
    if object_id:
        _record_manager_revision(draft, user, 'Published baseline')
    return draft


def _serialize_form(module, form, obj):
    _, field_names = CRUD_MODELS[module]
    payload = {}
    model = CRUD_MODELS[module][0]
    for field_name in field_names:
        if field_name not in form.cleaned_data:
            continue
        field = model._meta.get_field(field_name)
        value = form.cleaned_data[field_name]
        if value is None and not field.null and field.has_default():
            value = field.get_default()
        if field.many_to_many:
            value = list(value.values_list('pk', flat=True))
        elif field.is_relation:
            value = value.pk if value else None
        elif isinstance(field, models.FileField):
            if isinstance(value, UploadedFile):
                upload_name = field.generate_filename(obj, value.name)
                value = field.storage.save(upload_name, value, max_length=field.max_length)
            elif isinstance(value, FieldFile):
                value = value.name
            elif value is False or value is None:
                value = ''
        payload[field_name] = _json_safe(value)
    return payload


def _apply_manager_payload(module, payload, obj=None):
    model, field_names = CRUD_MODELS[module]
    instance = obj or model()
    many_to_many_values = {}
    for field_name in field_names:
        if field_name not in payload:
            continue
        field = model._meta.get_field(field_name)
        value = payload[field_name]
        if field.many_to_many:
            many_to_many_values[field_name] = value or []
        elif field.is_relation:
            setattr(instance, field.attname, value)
        elif isinstance(field, models.DateTimeField):
            setattr(instance, field_name, field.to_python(value) if value else None)
        elif isinstance(field, models.FileField):
            setattr(instance, field_name, value or '')
        else:
            setattr(instance, field_name, value)
    return instance, many_to_many_values


def _manager_media_previews(module, payload):
    from django.core.files.storage import default_storage

    model, field_names = CRUD_MODELS[module]
    previews = []
    for field_name in field_names:
        field = model._meta.get_field(field_name)
        path = payload.get(field_name)
        if isinstance(field, models.FileField) and path:
            preview = {
                'name': field_name,
                'url': default_storage.url(path),
            }
            if module == 'team':
                preview['is_image'] = os.path.splitext(path)[1].lower() in {
                    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.avif',
                }
            previews.append(preview)
    return previews


def _selected_manager_media(module, request, form):
    selected = {}
    model, field_names = CRUD_MODELS[module]
    for field_name in field_names:
        field = model._meta.get_field(field_name)
        if not isinstance(field, models.FileField):
            continue
        asset_id = request.POST.get(f'media_asset_{field_name}', '').strip()
        if not asset_id:
            continue
        if request.FILES.get(field_name):
            form.add_error(field_name, 'Choose either an uploaded file or a Media Library image, not both.')
            continue
        try:
            asset = MediaAsset.objects.get(pk=asset_id)
        except (MediaAsset.DoesNotExist, ValueError, TypeError):
            form.add_error(field_name, 'Select an image that exists in the Media Library.')
            continue
        if not asset.file_type.startswith('image/'):
            form.add_error(field_name, 'Only images can be selected for this field.')
            continue
        if module == 'settings' and field_name in (
            'logo', 'alternative_logo', 'company_name_image', 'favicon',
        ):
            extension = os.path.splitext(asset.file.name)[1].lower()
            allowed_extensions = {
                'logo': {'.png', '.jpg', '.jpeg', '.webp'},
                'alternative_logo': {'.png', '.jpg', '.jpeg', '.webp'},
                'company_name_image': {'.png', '.jpg', '.jpeg', '.webp'},
                'favicon': {'.png', '.jpg', '.jpeg', '.webp', '.ico', '.gif'},
            }[field_name]
            if extension not in allowed_extensions:
                supported_formats = (
                    'PNG, JPG/JPEG, WebP, ICO, or GIF'
                    if field_name == 'favicon'
                    else 'PNG, JPG/JPEG, or WebP'
                )
                form.add_error(
                    field_name,
                    f'Select a {supported_formats} image. SVG branding images are disabled.',
                )
                continue
            if asset.size > 5 * 1024 * 1024:
                form.add_error(field_name, 'Branding images must be 5 MB or smaller.')
                continue
        selected[field_name] = asset
    return selected


def _set_publication_state(module, obj, published):
    field_name, published_value = PUBLICATION_FIELDS[module]
    setattr(obj, field_name, published_value if published else ('draft' if field_name == 'status' else False))


def _is_manager_object_published(module, obj):
    publication = PUBLICATION_FIELDS.get(module)
    if not publication:
        return True
    field_name, published_value = publication
    return getattr(obj, field_name) == published_value


def _publish_manager_draft(draft, user, request):
    module = draft.module
    model, _ = CRUD_MODELS[module]
    obj = None
    if draft.object_id:
        obj = model.objects.select_for_update().filter(pk=draft.object_id).first()
        if obj is None:
            raise Http404
    elif module in ('home', 'settings', 'seo'):
        obj = model.objects.select_for_update().order_by('pk').first()

    if draft.is_deleted:
        if not obj or module not in PUBLICATION_FIELDS:
            raise ValidationError('This content cannot be removed through the publish workflow.')
        _record_manager_revision(
            draft,
            user,
            'Published version before removal',
            payload=_serialize_instance(module, obj),
            is_deleted=False,
        )
        _set_publication_state(module, obj, published=False)
        obj.save()
        draft.state = 'unpublished'
        draft.save(update_fields=['state', 'updated_at'])
        ActivityLog.objects.create(
            user=user,
            action='unpublished',
            object_type=model.__name__,
            object_id=str(obj.pk),
            description='Published staged content removal',
            ip_address=request.META.get('REMOTE_ADDR'),
        )
        return obj

    if obj:
        current_payload = _serialize_instance(module, obj)
        if current_payload != draft.payload:
            _record_manager_revision(
                draft,
                user,
                'Published version before changes',
                payload=current_payload,
                is_deleted=False,
            )
    instance, many_to_many_values = _apply_manager_payload(module, draft.payload, obj)
    if module in PUBLICATION_FIELDS:
        _set_publication_state(module, instance, published=True)
    if module == 'content' and not instance.author_id:
        instance.author = draft.created_by or user
    instance.full_clean()
    instance.save()
    for field_name, values in many_to_many_values.items():
        getattr(instance, field_name).set(values)
    draft.object_id = str(instance.pk)
    draft.state = 'published'
    draft.is_deleted = False
    draft.updated_by = user
    draft.save(update_fields=['object_id', 'state', 'is_deleted', 'updated_by', 'updated_at'])
    ActivityLog.objects.create(
        user=user,
        action='published',
        object_type=model.__name__,
        object_id=str(instance.pk),
        description='Published manager draft',
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    return instance


def _manager_form(request, module, obj=None, draft=None):
    model, field_names = CRUD_MODELS[module]
    if module == 'settings':
        form_class = SiteSettingsForm
    elif module == 'home':
        form_class = HomePageManagerForm
    elif module == 'home_slides':
        form_class = HomeHeroSlideManagerForm
    elif module == 'services':
        form_class = ServiceManagerForm
    elif module == 'about':
        form_class = AboutSectionManagerForm
    else:
        form_class = forms.modelform_factory(
            model,
            form=ImageDisplayManagerForm if module == 'team' else forms.ModelForm,
            fields=field_names,
        )
    initial = draft.payload if draft else None
    if request.method == 'POST':
        form = form_class(request.POST, request.FILES, instance=obj, initial=initial)
        if form.is_valid():
            selected_media = _selected_manager_media(module, request, form)
            if not form.errors:
                try:
                    saved_payload = _serialize_form(module, form, obj or model())
                except CloudinaryNotAllowed:
                    form.add_error(
                        None,
                        'Cloudinary denied this upload because the configured API key '
                        'does not have asset-create permission. Enable upload/create '
                        'permission in Cloudinary, update CLOUDINARY_URL in Render, '
                        'and try again.',
                    )
            if not form.errors:
                saved_payload.update({
                    field_name: asset.file.name
                    for field_name, asset in selected_media.items()
                })
                draft = draft or _get_or_create_manager_draft(module, obj, request.user)
                draft.payload = saved_payload
                draft.state = 'draft'
                draft.is_deleted = False
                draft.updated_by = request.user
                draft.save(update_fields=['payload', 'state', 'is_deleted', 'updated_by', 'updated_at'])
                _record_manager_revision(draft, request.user, 'Draft saved')
                ActivityLog.objects.create(
                    user=request.user,
                    action='updated' if draft.object_id else 'created',
                    object_type=model.__name__,
                    object_id=draft.object_id or str(draft.pk),
                    description='Saved a manager draft',
                    ip_address=request.META.get('REMOTE_ADDR'),
                )
                messages.success(request, 'Draft saved. The published website has not changed.')
                return redirect('dashboard_managed_draft_edit', module=module, draft_id=draft.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = form_class(instance=obj, initial=initial)
    preview_payload = draft.payload if draft else (_serialize_instance(module, obj) if obj else {})
    return render(request, 'dashboard/form.html', {
        'form': form,
        'module': module,
        'module_label': {
            'home_slides': 'Home Slides',
            'relationships': 'Clients & Partners',
            'animated_icons': 'Animated Icons',
        }.get(module, module.replace('_', ' ').title()),
        'object': obj,
        'draft': draft,
        'managed_content': True,
        'image_preview_profile': 'team' if module == 'team' else '',
        'file_previews': _manager_media_previews(module, preview_payload),
        'revisions': draft.revisions.select_related('created_by').all() if draft else [],
    })


def _home_preview_context(home_page, hero_slides=None):
    from django.db.models import Q

    sections = list(AboutSection.objects.filter(active=True))
    section_context = about_sections_context(sections)
    if hero_slides is None:
        hero_slides = HomeHeroSlide.objects.filter(home=home_page, active=True) if home_page else []
    return {
        'home': home_page,
        'home_copy': home_page or HomePage(),
        **section_context,
        'hero_slides': hero_slides,
        'services': Service.objects.filter(status='published').order_by('order')[:6],
        'products': Product.objects.filter(status='published').order_by('order').prefetch_related('images')[:6],
        'team': TeamMember.objects.filter(active=True).order_by('order')[:4],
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
    }


def media_placement_targets():
    targets = {}

    def add_field(key, obj, field_name, label):
        image = getattr(obj, field_name)
        targets[key] = {
            'object': obj,
            'field_name': field_name,
            'current_path': image.name if image else '',
            'label': label,
        }

    def add_section_config(section, config_name, label, model_field=None):
        config = section.config if isinstance(section.config, dict) else {}
        targets[f'section:{section.pk}:{config_name}'] = {
            'object': section,
            'field_name': model_field,
            'config_name': config_name,
            'current_path': config.get(config_name, ''),
            'label': label,
        }

    for home in HomePage.objects.all():
        add_field(f'home:{home.pk}:hero_image', home, 'hero_image', f'Homepage hero image — {home.hero_heading}')
        add_field(
            f'home:{home.pk}:hero_background_image',
            home,
            'hero_background_image',
            f'Homepage fallback background (used when no slides are active) — {home.hero_heading}',
        )
    for slide in HomeHeroSlide.objects.select_related('home').all():
        add_field(f'home_slide:{slide.pk}:image', slide, 'image', f'Homepage carousel slide — {slide.heading}')
    for service in Service.objects.all():
        add_field(f'service:{service.pk}:cover_image', service, 'cover_image', f'Service card image — {service.title}')
        add_field(f'service:{service.pk}:icon_image', service, 'icon_image', f'Service card icon — {service.title}')
    for product in Product.objects.all():
        add_field(f'product:{product.pk}:cover_image', product, 'cover_image', f'Product card image — {product.name}')
        add_field(f'product:{product.pk}:icon_image', product, 'icon_image', f'Product card icon — {product.name}')
        add_field(f'product:{product.pk}:logo', product, 'logo', f'Product logo — {product.name}')
    for member in TeamMember.objects.all():
        add_field(f'team:{member.pk}:profile_image', member, 'profile_image', f'Team profile — {member.name}')
    for article in Article.objects.all():
        add_field(f'article:{article.pk}:featured_image', article, 'featured_image', f'Article image — {article.title}')
    for section in AboutSection.objects.all():
        add_field(f'about:{section.pk}:image', section, 'image', f'About section image — {section.title}')
    for page in Page.objects.all():
        add_field(f'page:{page.pk}:featured_image', page, 'featured_image', f'Page image — {page.title}')
        add_field(f'page:{page.pk}:og_image', page, 'og_image', f'Social sharing image — {page.title}')
    for section in PageSection.objects.select_related('page').all():
        section_name = section.heading or section.get_section_type_display()
        add_section_config(section, 'image_url', f'Section image — {section.page.title}: {section_name}', 'image')
        add_section_config(section, 'hover_image_url', f'Section hover image — {section.page.title}: {section_name}')
        add_section_config(section, 'background_image_url', f'Section background — {section.page.title}: {section_name}')
    for site in SiteSettings.objects.all():
        add_field(f'settings:{site.pk}:logo', site, 'logo', 'Website logo')
        add_field(f'settings:{site.pk}:alternative_logo', site, 'alternative_logo', 'Alternative website logo')
        add_field(f'settings:{site.pk}:company_name_image', site, 'company_name_image', 'Website company name image')
        add_field(f'settings:{site.pk}:favicon', site, 'favicon', 'Website favicon')
    for seo in SEOSettings.objects.all():
        add_field(f'seo:{seo.pk}:og_image', seo, 'og_image', 'Default social sharing image')
    return targets


def _media_reference_path(value):
    value = str(value or '').split('?', 1)[0].split('#', 1)[0]
    media_url = settings.MEDIA_URL
    if media_url and value.startswith(media_url):
        value = value[len(media_url):]
    return value.lstrip('/')


def _clear_media_reference(value, asset_path):
    if isinstance(value, dict):
        cleared = {}
        changed = False
        for key, item in value.items():
            cleared_item, item_changed = _clear_media_reference(item, asset_path)
            cleared[key] = cleared_item
            changed = changed or item_changed
        return (cleared, True) if changed else (value, False)
    if isinstance(value, list):
        cleared = []
        changed = False
        for item in value:
            cleared_item, item_changed = _clear_media_reference(item, asset_path)
            cleared.append(cleared_item)
            changed = changed or item_changed
        return (cleared, True) if changed else (value, False)
    if isinstance(value, str) and value and _media_reference_path(value) == asset_path:
        return '', True
    return value, False


def _clear_media_asset_references(file_name):
    asset_path = _media_reference_path(file_name)
    if not asset_path:
        return

    for target in media_placement_targets().values():
        target_obj = target['object']
        changed_fields = []
        config_name = target.get('config_name')
        if config_name:
            config = target_obj.config if isinstance(target_obj.config, dict) else {}
            cleared_value, changed = _clear_media_reference(
                config.get(config_name),
                asset_path,
            )
            if changed:
                config[config_name] = cleared_value
                target_obj.config = config
                changed_fields.append('config')

        field_name = target.get('field_name')
        if field_name:
            image = getattr(target_obj, field_name)
            if image and _media_reference_path(image.name) == asset_path:
                setattr(target_obj, field_name, '')
                changed_fields.append(field_name)

        if changed_fields:
            target_obj.save(update_fields=list(dict.fromkeys(changed_fields)))

    for page in Page.objects.all():
        changed_fields = []
        for field_name in ('draft_config', 'published_config'):
            snapshot = getattr(page, field_name)
            cleared_snapshot, changed = _clear_media_reference(snapshot, asset_path)
            if changed:
                setattr(page, field_name, cleared_snapshot)
                changed_fields.append(field_name)
        if changed_fields:
            changed_fields.append('updated_at')
            page.save(update_fields=changed_fields)

    for draft in ManagedContentDraft.objects.all():
        cleared_payload, changed = _clear_media_reference(draft.payload, asset_path)
        if changed:
            draft.payload = cleared_payload
            draft.save(update_fields=['payload', 'updated_at'])

    for revision in ManagedContentRevision.objects.all():
        cleared_snapshot, changed = _clear_media_reference(revision.snapshot, asset_path)
        if changed:
            revision.snapshot = cleared_snapshot
            revision.save(update_fields=['snapshot'])

    for revision in SectionRevision.objects.all():
        cleared_snapshot, changed = _clear_media_reference(revision.snapshot, asset_path)
        if changed:
            revision.snapshot = cleared_snapshot
            revision.save(update_fields=['snapshot'])


def _assign_media_asset(asset, target):
    target_obj = target['object']
    if target.get('config_name'):
        config = target_obj.config if isinstance(target_obj.config, dict) else {}
        config[target['config_name']] = f'{settings.MEDIA_URL}{asset.file.name}'
        target_obj.config = config
        fields = ['config']
        if target.get('field_name'):
            setattr(target_obj, target['field_name'], asset.file.name)
            fields.append(target['field_name'])
        target_obj.save(update_fields=fields)

        page = target_obj.page
        page_fields = []
        for config_field in ('draft_config', 'published_config'):
            snapshot = getattr(page, config_field)
            sections = snapshot.get('sections') if isinstance(snapshot, dict) else None
            if isinstance(sections, list) and target_obj.order < len(sections):
                section_snapshot = sections[target_obj.order]
                if isinstance(section_snapshot, dict):
                    section_config = section_snapshot.get('config')
                    if not isinstance(section_config, dict):
                        section_config = {}
                    section_config[target['config_name']] = f'{settings.MEDIA_URL}{asset.file.name}'
                    section_snapshot['config'] = section_config
                    sections[target_obj.order] = section_snapshot
                    snapshot['sections'] = sections
                    setattr(page, config_field, snapshot)
                    page_fields.append(config_field)
        if page_fields:
            page_fields.append('updated_at')
            page.save(update_fields=page_fields)
        return

    setattr(target_obj, target['field_name'], asset.file.name)
    fields = [target['field_name']]
    if hasattr(target_obj, 'card_visual'):
        if target['field_name'] == 'cover_image':
            target_obj.card_visual = 'cover'
            fields.append('card_visual')
        elif target['field_name'] in ('icon_image', 'logo'):
            target_obj.card_visual = 'icon'
            fields.append('card_visual')
    target_obj.save(update_fields=fields)


@login_required
def dashboard_list(request, module):
    if module == 'theme':
        return redirect('theme_manager')
    if module not in CRUD_MODELS:
        raise Http404
    if module in ('theme','settings','seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    if module == 'home_slides' and not HomePage.objects.exists():
        messages.info(request, 'Create homepage settings first, then add carousel slides.')
        return redirect('dashboard_create', module='home')
    if module == 'media':
        if request.method == 'POST' and request.POST.get('action') == 'assign_asset':
            asset = get_object_or_404(MediaAsset, pk=request.POST.get('asset_id'))
            if not asset.file_type.startswith('image/'):
                messages.error(request, 'Only image files can be placed on the website.')
                return redirect('dashboard_list', module='media')
            targets = media_placement_targets()
            target = targets.get(request.POST.get('target'))
            if not target:
                messages.error(request, 'Choose a valid image placement.')
                return redirect('dashboard_list', module='media')
            with transaction.atomic():
                _assign_media_asset(asset, target)
                ActivityLog.objects.create(
                    user=request.user,
                    action='updated',
                    object_type='MediaAsset',
                    object_id=str(asset.pk),
                    description=f"Placed image in {target['label']}",
                    ip_address=request.META.get('REMOTE_ADDR'),
                )
            messages.success(request, f"Image updated: {target['label']}.")
            return redirect('dashboard_list', module='media')

        search = request.GET.get('q', '').strip()
        media_type = request.GET.get('type', '').strip()
        queryset = MediaAsset.objects.all()
        if search:
            queryset = queryset.filter(
                models.Q(name__icontains=search)
                | models.Q(alt_text__icontains=search)
                | models.Q(file__icontains=search)
            )
        if media_type == 'image':
            queryset = queryset.filter(file_type__startswith='image/')
        elif media_type == 'video':
            queryset = queryset.exclude(file_type__startswith='image/').filter(
                models.Q(file_type__startswith='video/')
                | models.Q(file__iendswith='.mov')
                | models.Q(file__iendswith='.m4v')
            )
        elif media_type == 'document':
            queryset = queryset.filter(
                models.Q(file_type__startswith='application/pdf')
                | models.Q(file_type__startswith='application/msword')
                | models.Q(file__iendswith='.pdf')
                | models.Q(file__iendswith='.doc')
                | models.Q(file__iendswith='.docx')
            )
        page = Paginator(queryset, 20).get_page(request.GET.get('page'))
        targets = media_placement_targets()
        rows = []
        for asset in page.object_list:
            asset_path = _media_reference_path(asset.file.name)
            rows.append({
                'object': asset,
                'is_image': asset.file_type.startswith('image/'),
                'used_in': [
                    target['label']
                    for target in targets.values()
                    if target['current_path'] and _media_reference_path(target['current_path']) == asset_path
                ],
            })
        return render(request, 'dashboard/media/list.html', {
            'module': module,
            'page': page,
            'rows': rows,
            'search': search,
            'media_type': media_type,
            'placement_choices': [(key, target['label']) for key, target in targets.items()],
        })
    model, fields = CRUD_MODELS[module]
    queryset = model.objects.all().order_by('pk')
    search = request.GET.get('q', '').strip()
    if search:
        searchable_fields = [
            field.name for field in model._meta.get_fields()
            if field.concrete and field.get_internal_type() in (
                'CharField', 'TextField', 'SlugField', 'EmailField', 'URLField'
            )
        ]
        if searchable_fields:
            search_query = models.Q()
            for field_name in searchable_fields:
                search_query |= models.Q(**{f'{field_name}__icontains': search})
            queryset = queryset.filter(search_query)
        else:
            queryset = queryset.none()
    page = Paginator(queryset, 20).get_page(request.GET.get('page'))
    manager_drafts = list(ManagedContentDraft.objects.filter(module=module)) if module in DRAFT_MODULES else []
    active_drafts = {
        draft.object_id: draft
        for draft in manager_drafts
        if draft.object_id and draft.state == 'draft'
    }
    history_drafts = {}
    for managed_draft in manager_drafts:
        if managed_draft.object_id and managed_draft.object_id not in history_drafts:
            history_drafts[managed_draft.object_id] = managed_draft
    rows = []
    for obj in page.object_list:
        label = next((
            str(value) for field_name in ('title', 'name', 'label', 'company_name', 'hero_heading')
            if (value := getattr(obj, field_name, None))
        ), str(obj))
        status_value = getattr(obj, 'status', None)
        if status_value is None and hasattr(obj, 'active'):
            status_value = 'Active' if obj.active else 'Inactive'
        draft = active_drafts.get(str(obj.pk))
        if draft and draft.is_deleted:
            status_value = 'Pending deletion'
        elif draft:
            status_value = f'{status_value or "Published"} · Draft changes'
        updated_value = getattr(obj, 'updated_at', None) or getattr(obj, 'created_at', None)
        rows.append({
            'object': obj,
            'label': label,
            'status': status_value or '—',
            'updated': updated_value,
            'draft': draft,
            'history': draft or history_drafts.get(str(obj.pk)),
            'is_published': _is_manager_object_published(module, obj),
        })
    if module in DRAFT_MODULES:
        new_drafts = [draft for draft in manager_drafts if not draft.object_id and draft.state == 'draft']
        for draft in new_drafts:
            label = next((
                str(draft.payload.get(name))
                for name in ('title', 'name', 'label', 'company_name', 'hero_heading', 'heading')
                if draft.payload.get(name)
            ), f'New {module.replace("_", " ")}')
            if search and search.casefold() not in label.casefold():
                continue
            rows.append({
                'object': None,
                'label': label,
                'status': 'Pending deletion' if draft.is_deleted else 'Draft',
                'updated': draft.updated_at,
                'draft': draft,
                'history': draft,
                'is_published': False,
            })
    return render(request, 'dashboard/list.html', {
        'module': module, 'objects': page, 'page': page,
        'rows': rows, 'fields': fields, 'search': search,
        'module_label': {
            'home_slides': 'Home Slides',
            'relationships': 'Clients & Partners',
        }.get(module, module.replace('_', ' ').title()),
    })


@login_required
@require_GET
def dashboard_media_picker_api(request):
    if not can_manage(request):
        raise Http404
    queryset = MediaAsset.objects.filter(file_type__startswith='image/').exclude(file='')
    search = request.GET.get('q', '').strip()
    if search:
        queryset = queryset.filter(
            models.Q(name__icontains=search)
            | models.Q(alt_text__icontains=search)
            | models.Q(file__icontains=search)
        )
    results = []
    for asset in queryset[:50]:
        results.append({
            'id': asset.pk,
            'name': asset.name,
            'alt_text': asset.alt_text,
            'url': asset.file.url,
            'file_type': asset.file_type,
            'size': asset.size,
            'width': asset.width,
            'height': asset.height,
        })
    return JsonResponse({'results': results})


@login_required
def dashboard_edit(request, module, pk=None):
    if module == 'theme':
        return redirect('theme_manager')
    if module not in CRUD_MODELS:
        raise Http404
    if module in ('theme','settings','seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    if module == 'home_slides' and not HomePage.objects.exists():
        messages.info(request, 'Create homepage settings first, then add carousel slides.')
        return redirect('dashboard_create', module='home')
    model, fields = CRUD_MODELS[module]
    obj = get_object_or_404(model, pk=pk) if pk else None
    if module in ('home', 'settings', 'seo') and obj is None:
        obj = model.objects.order_by('pk').first()
    if module in DRAFT_MODULES:
        if obj:
            draft = ManagedContentDraft.objects.filter(
                module=module,
                object_id=str(obj.pk),
                state='draft',
            ).first()
            if draft:
                return redirect('dashboard_managed_draft_edit', module=module, draft_id=draft.pk)
        return _manager_form(request, module, obj)
    form_class = (
        SiteSettingsForm
        if module == 'settings'
        else forms.modelform_factory(
            model,
            form=ImageDisplayManagerForm if module == 'team' else forms.ModelForm,
            fields=fields,
        )
    )
    if request.method == 'POST':
        form = form_class(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            saved = form.save(commit=False)
            if module == 'content' and not getattr(saved, 'author_id', None):
                saved.author = request.user
            if module == 'media':
                saved.uploaded_by = request.user
            saved.save()
            if module == 'content':
                form.save_m2m()
            ActivityLog.objects.create(
                user=request.user, action='updated' if obj else 'created',
                object_type=model.__name__, object_id=str(saved.pk),
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            messages.success(request, f'{model.__name__} saved successfully.')
            return redirect('dashboard_list', module=module)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = form_class(instance=obj)
    file_previews = []
    if module == 'settings' and obj:
        for field_name in ('logo', 'alternative_logo', 'company_name_image', 'favicon'):
            image = getattr(obj, field_name)
            if image:
                file_previews.append({'name': field_name, 'url': image.url})
    return render(request, 'dashboard/form.html', {
        'form': form,
        'module': module,
        'module_label': 'Home Slides' if module == 'home_slides' else module.replace('_', ' ').title(),
        'object': obj,
        'file_previews': file_previews,
        'image_preview_profile': 'team' if module == 'team' else '',
    })


@login_required
def dashboard_managed_draft_edit(request, module, draft_id):
    if module not in DRAFT_MODULES or module not in CRUD_MODELS:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    draft = get_object_or_404(ManagedContentDraft, pk=draft_id, module=module)
    model = CRUD_MODELS[module][0]
    obj = get_object_or_404(model, pk=draft.object_id) if draft.object_id else None
    if not obj and module in ('home', 'settings', 'seo'):
        obj = model()
    return _manager_form(request, module, obj, draft)


@login_required
@require_POST
@transaction.atomic
def dashboard_managed_draft_delete(request, module, draft_id):
    if module not in DRAFT_MODULES or module not in PUBLICATION_FIELDS:
        raise Http404
    if not can_manage(request):
        raise Http404
    draft = get_object_or_404(
        ManagedContentDraft.objects.select_for_update(),
        pk=draft_id,
        module=module,
        object_id='',
    )
    ActivityLog.objects.create(
        user=request.user,
        action='deleted',
        object_type=CRUD_MODELS[module][0].__name__,
        object_id=str(draft.pk),
        description='Discarded an unpublished new-content draft',
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    draft.delete()
    messages.success(request, 'Unpublished draft discarded.')
    return redirect('dashboard_list', module=module)


@login_required
@require_POST
@transaction.atomic
def dashboard_managed_draft_publish(request, module, draft_id):
    if module not in DRAFT_MODULES or module not in CRUD_MODELS:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_publish(request):
        raise Http404
    try:
        draft = ManagedContentDraft.objects.select_for_update().get(
            pk=draft_id,
            module=module,
        )
    except (ManagedContentDraft.DoesNotExist, ValueError):
        messages.error(request, 'This draft no longer exists. It may have been deleted or replaced; return to the manager and open a current draft.')
        return redirect('dashboard_list', module=module)
    try:
        _publish_manager_draft(draft, request.user, request)
    except ValidationError as error:
        messages.error(request, f'Unable to publish: {"; ".join(error.messages)}')
        return redirect('dashboard_managed_draft_edit', module=module, draft_id=draft.pk)
    if draft.state == 'unpublished':
        messages.success(request, 'The staged removal is now published; the item is no longer visible publicly.')
    else:
        messages.success(request, 'Draft published successfully.')
    return redirect('dashboard_list', module=module)


@login_required
@xframe_options_sameorigin
def dashboard_managed_draft_preview(request, module, draft_id):
    if module not in DRAFT_MODULES or module not in CRUD_MODELS:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    draft = get_object_or_404(ManagedContentDraft, pk=draft_id, module=module)
    model = CRUD_MODELS[module][0]
    obj = get_object_or_404(model, pk=draft.object_id) if draft.object_id else None
    if obj is None and module in ('home', 'settings', 'seo'):
        obj = model.objects.order_by('pk').first()
    instance, _ = _apply_manager_payload(module, draft.payload, obj)
    if instance.pk is None:
        instance.pk = -(draft.pk.int % 2000000000 + 1)
    if module in PUBLICATION_FIELDS:
        _set_publication_state(module, instance, published=not draft.is_deleted)
    if module == 'content' and not instance.author_id:
        instance.author = draft.created_by or request.user

    context = global_context(request)
    template = 'public/home.html'
    if module == 'home':
        home_page = instance
        context.update(_home_preview_context(home_page))
    elif module == 'home_slides':
        home_page = instance.home if instance.home_id else HomePage.objects.order_by('pk').first()
        slides = list(HomeHeroSlide.objects.filter(home=home_page, active=True)) if home_page else []
        slides = [slide for slide in slides if slide.pk != instance.pk]
        if not draft.is_deleted:
            slides.append(instance)
        slides.sort(key=lambda slide: (slide.order, slide.pk or 0))
        context.update(_home_preview_context(home_page, hero_slides=slides))
    elif module == 'services':
        context['service'] = instance
        template = 'public/service_detail.html'
    elif module == 'products':
        context['product'] = instance
        template = 'public/product_detail.html'
    elif module == 'team':
        members = list(TeamMember.objects.filter(active=True))
        members = [member for member in members if member.pk != instance.pk]
        if not draft.is_deleted:
            members.append(instance)
        members.sort(key=lambda member: (member.order, member.pk or 0))
        context['team'] = members
        template = 'public/team.html'
    elif module == 'content':
        context['article'] = instance
        template = 'public/content_detail.html'
    elif module == 'about':
        if instance.section_type == 'process':
            process_steps = list(AboutSection.objects.filter(
                active=True,
                section_type='process',
            ).exclude(pk=instance.pk))
            if not draft.is_deleted and instance.active:
                process_steps.append(instance)
            process_steps.sort(key=lambda step: (step.order, step.pk or 0))
            context['process_steps'] = process_steps[:5]
            context['services'] = Paginator(
                Service.objects.filter(status='published').order_by('order'),
                12,
            ).get_page(None)
            template = 'public/service_list.html'
        else:
            sections = list(AboutSection.objects.filter(active=True))
            sections = [section for section in sections if section.pk != instance.pk]
            if not draft.is_deleted:
                sections.append(instance)
            sections.sort(key=lambda section: (section.order, section.pk or 0))
            context['sections'] = sections
            context.update(about_sections_context(sections))
            context['source_content'] = None
            template = 'public/about.html'
    elif module == 'settings':
        context.update({
            'site': instance,
            'brand_name': instance.company_name or 'WhiteRay Technologies',
            'site_description': instance.website_description or '',
            'logo_width': instance.logo_width,
            'logo_height': instance.logo_height,
        })
        preview_page = request.GET.get('preview_page')
        if preview_page == 'products':
            context['products'] = Paginator(
                Product.objects.filter(status='published').order_by('order').prefetch_related('images'),
                12,
            ).get_page(None)
            template = 'public/product_list.html'
        elif preview_page == 'product-detail':
            product = Product.objects.filter(status='published').order_by('order').prefetch_related('images').first()
            if product:
                context['product'] = product
                template = 'public/product_detail.html'
            else:
                context['products'] = Paginator(
                    Product.objects.filter(status='published').order_by('order').prefetch_related('images'),
                    12,
                ).get_page(None)
                template = 'public/product_list.html'
        elif preview_page == 'services':
            context['services'] = Paginator(
                Service.objects.filter(status='published').order_by('order'),
                12,
            ).get_page(None)
            context['process_steps'] = AboutSection.objects.filter(
                active=True,
                section_type='process',
            )[:5]
            template = 'public/service_list.html'
        elif preview_page == 'about':
            sections = list(AboutSection.objects.filter(active=True))
            context['sections'] = sections
            context.update(about_sections_context(sections))
            template = 'public/about.html'
        elif preview_page == 'team':
            context['team'] = TeamMember.objects.filter(active=True).order_by('order', 'name')
            template = 'public/team.html'
        elif preview_page == 'contact':
            contact_page = Page.objects.filter(
                page_type='contact',
                status='published',
            ).order_by('pk').first()
            if contact_page:
                published_snapshot = contact_page.published_config.get('sections')
                context.update({
                    'page': contact_page,
                    'sections': section_context(
                        contact_page,
                        published_snapshot or [],
                        fallback='sections' not in contact_page.published_config,
                    ),
                })
                question, answer = contact_captcha_for_request(request, force_new=True)
                context['contact_form'] = ContactInquiryForm(captcha_answer=answer)
                context['captcha_question'] = question
                template = 'public/dynamic_page.html'
    elif module == 'navigation':
        nav_items = list(context['nav_items'])
        nav_items = [item for item in nav_items if item.pk != instance.pk]
        if not draft.is_deleted and not instance.parent_id and instance.active:
            nav_items.append(instance)
        nav_items.sort(key=lambda item: (item.order, item.pk or 0))
        context['nav_items'] = nav_items
    elif module == 'seo':
        context['seo_settings'] = instance
        metadata = instance.page_metadata if isinstance(instance.page_metadata, dict) else {}
        context['page_meta'] = metadata.get(request.path, {})

    context['managed_draft_preview'] = True
    context['managed_draft'] = draft
    return render(request, template, context)


@login_required
@require_POST
@transaction.atomic
def dashboard_managed_draft_restore(request, module, draft_id, revision_pk):
    if module not in DRAFT_MODULES or module not in CRUD_MODELS:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    draft = get_object_or_404(
        ManagedContentDraft.objects.select_for_update(),
        pk=draft_id,
        module=module,
    )
    revision = get_object_or_404(ManagedContentRevision, pk=revision_pk, draft=draft)
    snapshot = revision.snapshot
    draft.payload = snapshot.get('payload', {})
    draft.is_deleted = bool(snapshot.get('is_deleted', False))
    draft.state = 'draft'
    draft.updated_by = request.user
    draft.save(update_fields=['payload', 'is_deleted', 'state', 'updated_by', 'updated_at'])
    _record_manager_revision(draft, request.user, f'Restored revision {revision.pk} as draft')
    ActivityLog.objects.create(
        user=request.user,
        action='restored',
        object_type=CRUD_MODELS[module][0].__name__,
        object_id=draft.object_id or str(draft.pk),
        description=f'Restored revision {revision.pk} as an unpublished draft',
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    messages.success(request, 'Revision restored as a draft. It has not been published.')
    return redirect('dashboard_managed_draft_edit', module=module, draft_id=draft.pk)


@login_required
def dashboard_managed_history(request, module, pk):
    if module not in DRAFT_MODULES or module not in CRUD_MODELS:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    obj = get_object_or_404(CRUD_MODELS[module][0], pk=pk)
    draft = ManagedContentDraft.objects.filter(module=module, object_id=str(obj.pk)).first()
    return render(request, 'dashboard/history.html', {
        'module': module,
        'module_label': module.replace('_', ' ').title(),
        'object': obj,
        'draft': draft,
        'revisions': draft.revisions.select_related('created_by').all() if draft else [],
    })


@login_required
@require_POST
@transaction.atomic
def dashboard_managed_unpublish(request, module, pk):
    if module not in PUBLICATION_FIELDS or module not in DRAFT_MODULES:
        raise Http404
    if module in ('settings', 'seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    model = CRUD_MODELS[module][0]
    obj = get_object_or_404(model.objects.select_for_update(), pk=pk)
    draft = ManagedContentDraft.objects.filter(
        module=module,
        object_id=str(obj.pk),
        state='draft',
    ).first()
    had_pending_draft = draft is not None
    draft = draft or _get_or_create_manager_draft(module, obj, request.user)
    _record_manager_revision(
        draft,
        request.user,
        'Published version before unpublishing',
        payload=_serialize_instance(module, obj),
        is_deleted=False,
    )
    _set_publication_state(module, obj, published=False)
    obj.save()
    if not had_pending_draft:
        draft.state = 'unpublished'
        draft.updated_by = request.user
        draft.save(update_fields=['state', 'updated_by', 'updated_at'])
    ActivityLog.objects.create(
        user=request.user,
        action='unpublished',
        object_type=model.__name__,
        object_id=str(obj.pk),
        description='Unpublished content from manager',
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    messages.success(request, 'Content unpublished. Existing draft changes, if any, remain unpublished.')
    return redirect('dashboard_list', module=module)


@login_required
def dashboard_delete(request, module, pk):
    if module == 'theme':
        return redirect('theme_manager')
    if module not in CRUD_MODELS:
        raise Http404
    if module in ('theme','settings','seo') and not can_view_settings(request):
        raise Http404
    if not can_manage(request):
        raise Http404
    model, _ = CRUD_MODELS[module]
    obj = get_object_or_404(model, pk=pk)
    if request.method == 'POST':
        if module == 'media':
            file_name = obj.file.name
            storage = obj.file.storage
            shared_asset = bool(
                file_name
                and MediaAsset.objects.filter(file=file_name).exclude(pk=obj.pk).exists()
            )
            with transaction.atomic():
                if file_name and not shared_asset:
                    _clear_media_asset_references(file_name)
                object_id = str(obj.pk)
                object_name = obj.name
                obj.delete()
                ActivityLog.objects.create(
                    user=request.user,
                    action='deleted',
                    object_type='MediaAsset',
                    object_id=object_id,
                    description=object_name,
                    ip_address=request.META.get('REMOTE_ADDR'),
                )
                if file_name and not shared_asset:
                    transaction.on_commit(
                        lambda storage=storage, name=file_name: storage.delete(name)
                    )
            messages.success(request, 'Media file deleted successfully.')
            return redirect('dashboard_list', module='media')
        if module in DRAFT_MODULES:
            if module not in PUBLICATION_FIELDS:
                messages.error(request, 'This core website configuration cannot be deleted.')
                return redirect('dashboard_list', module=module)
            draft = _get_or_create_manager_draft(module, obj, request.user)
            draft.is_deleted = True
            draft.state = 'draft'
            draft.updated_by = request.user
            draft.save(update_fields=['is_deleted', 'state', 'updated_by', 'updated_at'])
            _record_manager_revision(draft, request.user, 'Deletion staged')
            ActivityLog.objects.create(
                user=request.user,
                action='updated',
                object_type=model.__name__,
                object_id=str(obj.pk),
                description='Staged content removal; published version is unchanged',
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            messages.success(request, 'Removal saved as a draft. The published content is unchanged until you publish it.')
            return redirect('dashboard_list', module=module)
        name = str(obj)
        obj.delete()
        ActivityLog.objects.create(user=request.user, action='deleted', object_type=model.__name__, object_id=str(pk), description=name, ip_address=request.META.get('REMOTE_ADDR'))
        messages.success(request, 'Record deleted successfully.')
        return redirect('dashboard_list', module=module)
    return render(request, 'dashboard/delete.html', {
        'object': obj,
        'module': module,
        'staged': module in DRAFT_MODULES and module in PUBLICATION_FIELDS,
    })


class PageManagerForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = [
            'title', 'slug', 'parent', 'url_path', 'description', 'page_template', 'page_type',
            'featured_image', 'og_image', 'seo_title', 'seo_description', 'seo_keywords',
            'navigation_visible', 'footer_visible', 'indexable', 'display_order',
            'status', 'publication_date', 'scheduled_at',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'seo_description': forms.Textarea(attrs={'rows': 3}),
            'publication_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'scheduled_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['page_type'].choices = [
            choice for choice in self.fields['page_type'].choices
            if choice[0] != 'contact'
        ]
        self.fields['display_order'].label = 'Navbar position'
        self.fields['display_order'].help_text = (
            'Lower numbers appear farther left. New pages default to the last position.'
        )
        if not self.instance.pk:
            last_order = NavigationItem.objects.filter(
                parent=None,
            ).aggregate(last_order=Max('order'))['last_order']
            self.fields['display_order'].initial = (
                0 if last_order is None else last_order + 1
            )

    def clean_slug(self):
        slug = self.cleaned_data['slug']
        qs = Page.objects.filter(slug=slug)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A page already uses this slug.')
        return slug

    def clean_url_path(self):
        path = self.cleaned_data['url_path'].strip()
        if not path:
            path = '/' + (self.cleaned_data.get('slug') or slugify(self.cleaned_data['title'])) + '/'
        if not path.startswith('/'):
            path = '/' + path
        if not path.endswith('/'):
            path += '/'
        if path == '/contact/':
            raise forms.ValidationError('The Contact page is managed in Contact Manager.')
        if path in Page.RESERVED_URLS:
            raise forms.ValidationError('This URL is reserved by the website.')
        qs = Page.objects.filter(url_path=path)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A page already uses this URL.')
        return path


def _is_contact_page(page):
    return page.page_type == 'contact' or page.url_path.rstrip('/') == '/contact'


def _get_page_manager_object(pk):
    page = get_object_or_404(Page, pk=pk)
    if _is_contact_page(page):
        raise Http404
    return page


@login_required
def page_manager_list(request):
    if not can_manage(request):
        raise Http404
    queryset = Page.objects.exclude(
        models.Q(page_type='contact') | models.Q(url_path='/contact/')
    )
    search = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if search:
        queryset = queryset.filter(models.Q(title__icontains=search) | models.Q(slug__icontains=search))
    if status:
        queryset = queryset.filter(status=status)
    page = Paginator(queryset, 20).get_page(request.GET.get('page'))
    return render(request, 'dashboard/pages/list.html', {
        'objects': page, 'page': page, 'search': search, 'status': status,
        'status_choices': Page.STATUS_CHOICES,
    })


@login_required
def page_manager_edit(request, pk=None):
    if not can_manage(request):
        raise Http404
    obj = _get_page_manager_object(pk) if pk else None
    if request.method == 'POST':
        form = PageManagerForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            page = form.save(commit=False)
            old_path = obj.url_path if obj else ''
            if not page.author_id:
                page.author = request.user
            page.save()
            form.save_m2m()
            if old_path and old_path != page.url_path:
                PageRedirect.objects.update_or_create(
                    old_path=old_path,
                    defaults={'target_url': page.url_path},
                )
            if page.navigation_visible:
                navigation_label = page.title
                if len(navigation_label) > 80:
                    navigation_label = f'{navigation_label[:77].rstrip()}...'
                NavigationItem.objects.update_or_create(
                    url=page.url_path,
                    defaults={
                        'label': navigation_label,
                        'order': page.display_order,
                        'active': True,
                    },
                )
            else:
                NavigationItem.objects.filter(url=page.url_path).delete()
            ActivityLog.objects.create(
                user=request.user, action='updated' if obj else 'created',
                object_type='Page', object_id=str(page.pk),
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            messages.success(request, 'Page saved successfully.')
            return redirect('page_manager_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PageManagerForm(instance=obj)
    return render(request, 'dashboard/pages/form.html', {'form': form, 'object': obj})


@login_required
@require_POST
def page_manager_duplicate(request, pk):
    if not can_manage(request):
        raise Http404
    source = _get_page_manager_object(pk)
    slug = f'{source.slug}-copy'
    suffix = 2
    while Page.objects.filter(slug=slug).exists():
        slug = f'{source.slug}-copy-{suffix}'
        suffix += 1
    url_path = f'{source.url_path.rstrip("/")}-copy/'
    suffix = 2
    while Page.objects.filter(url_path=url_path).exists():
        url_path = f'{source.url_path.rstrip("/")}-copy-{suffix}/'
        suffix += 1
    duplicate = Page.objects.create(
        title=f'{source.title} (Copy)',
        slug=slug,
        url_path=url_path,
        description=source.description,
        page_template=source.page_template,
        page_type=source.page_type,
        featured_image=source.featured_image,
        seo_title=source.seo_title,
        seo_description=source.seo_description,
        seo_keywords=source.seo_keywords,
        navigation_visible=False,
        footer_visible=source.footer_visible,
        display_order=source.display_order,
        status='draft',
        draft_config=source.draft_config,
    )
    messages.success(request, 'Page duplicated as a draft.')
    return redirect('page_manager_edit', pk=duplicate.pk)


@login_required
@xframe_options_sameorigin
def page_manager_preview(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    from company_website.page_builder.views import section_context
    context = global_context(request)
    context.update({
        'page': page,
        'sections': section_context(
            page,
            page.draft_config.get('sections', []),
            fallback='sections' not in page.draft_config,
        ),
        'draft_preview': True,
        'services': Service.objects.filter(status='published')[:6],
        'products': Product.objects.filter(status='published')[:6],
        'team': TeamMember.objects.filter(active=True)[:6],
        'articles': Article.objects.filter(status='published', published_at__lte=timezone.now())[:6],
    })
    return render(request, 'public/dynamic_page.html', context)


@login_required
@require_POST
@transaction.atomic
def page_manager_publish(request, pk):
    if not can_publish(request):
        raise Http404
    page = _get_page_manager_object(pk)
    snapshot = page.draft_config or {'sections': []}
    SectionRevision.objects.create(
        page=page,
        snapshot=snapshot,
        created_by=request.user,
        note='Published from Visual Website Studio',
    )
    page.published_config = snapshot
    page.status = 'published'
    page.publication_date = timezone.now()
    page.save(update_fields=['published_config', 'status', 'publication_date', 'updated_at'])
    messages.success(request, 'Page published successfully.')
    return redirect('page_manager_list')


@login_required
@require_POST
def page_manager_unpublish(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    page.status = 'draft'
    page.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Page moved to draft.')
    return redirect('page_manager_list')


@login_required
@require_POST
def page_manager_archive(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    page.status = 'archived'
    page.save(update_fields=['status', 'updated_at'])
    NavigationItem.objects.filter(url=page.url_path).update(active=False)
    messages.success(request, 'Page archived.')
    return redirect('page_manager_list')


@login_required
@require_POST
def page_manager_restore(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    page.status = 'draft'
    page.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Page restored to draft.')
    return redirect('page_manager_list')


@login_required
@require_POST
@transaction.atomic
def page_revision_restore(request, pk, revision_pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    revision = get_object_or_404(SectionRevision, pk=revision_pk, page=page)
    snapshot = revision.snapshot
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('sections', []), list):
        messages.error(request, 'This revision has an invalid snapshot and could not be restored.')
        return redirect('visual_studio', pk=page.pk)
    page.draft_config = snapshot
    page.save(update_fields=['draft_config', 'updated_at'])
    SectionRevision.objects.create(
        page=page,
        snapshot=snapshot,
        created_by=request.user,
        note=f'Restored from revision #{revision.pk}',
    )
    ActivityLog.objects.create(
        user=request.user,
        action='restored',
        object_type='Page',
        object_id=str(page.pk),
        description=f'Restored draft from revision #{revision.pk}',
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    messages.success(request, 'Revision restored as a draft. Publish it to update the public page.')
    return redirect('visual_studio', pk=page.pk)


@login_required
def page_manager_delete(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    if request.method == 'POST':
        PageRedirect.objects.get_or_create(old_path=page.url_path, defaults={'target_url': '/'})
        NavigationItem.objects.filter(url=page.url_path).delete()
        page.delete()
        messages.success(request, 'Page deleted. The old URL redirects to its fallback destination.')
        return redirect('page_manager_list')
    return render(request, 'dashboard/pages/delete.html', {'object': page})


@login_required
def visual_studio(request, pk):
    if not can_manage(request):
        raise Http404
    page = _get_page_manager_object(pk)
    sections = page.draft_config.get('sections', [])
    if not sections:
        sections = [{
            'type': section.section_type,
            'heading': section.heading,
            'subtitle': section.subtitle,
            'description': section.description,
            'enabled': section.enabled,
            'config': section.config,
        } for section in page.sections.all()]
    return render(request, 'dashboard/pages/studio.html', {
        'page': page,
        'sections': sections,
        'revisions': page.revisions.select_related('created_by').order_by('-created_at')[:20],
    })


@login_required
def deployment_manager(request):
    if not can_manage(request):
        raise Http404
    records = DeploymentRecord.objects.all().order_by('-started_at')
    page = Paginator(records, 20).get_page(request.GET.get('page'))
    return render(request, 'dashboard/deployments/list.html', {
        'objects': page,
        'page': page,
        'configured': bool(os.environ.get('GITHUB_TOKEN') and os.environ.get('GITHUB_REPOSITORY')),
    })


@login_required
@require_POST
def deployment_trigger(request):
    if not can_manage(request):
        raise Http404
    token = os.environ.get('GITHUB_TOKEN', '').strip()
    repository = os.environ.get('GITHUB_REPOSITORY', '').strip()
    workflow = request.POST.get('workflow', 'deploy.yml').strip()
    branch = request.POST.get('branch', 'main').strip()
    record = DeploymentRecord.objects.create(
        branch=branch,
        workflow=workflow,
        started_by=request.user,
        status='failed',
    )
    if not token or not repository:
        record.log_output = 'GITHUB_TOKEN or GITHUB_REPOSITORY is not configured.'
        record.completed_at = timezone.now()
        record.save(update_fields=['log_output', 'completed_at', 'status'])
        ActivityLog.objects.create(
            user=request.user, action='deployment_failed', object_type='Deployment',
            object_id=str(record.pk), description=record.log_output,
            ip_address=request.META.get('REMOTE_ADDR'),
        )
        messages.error(request, record.log_output)
        return redirect('deployment_manager')
    url = f'https://api.github.com/repos/{repository}/actions/workflows/{workflow}/dispatches'
    payload = json.dumps({'ref': branch}).encode('utf-8')
    req = urllib_request.Request(
        url,
        data=payload,
        method='POST',
        headers={
            'Accept': 'application/vnd.github+json',
            'Authorization': f'Bearer {token}',
            'X-GitHub-Api-Version': '2022-11-28',
            'Content-Type': 'application/json',
            'User-Agent': 'WhiteRay-CMS',
        },
    )
    try:
        with urllib_request.urlopen(req, timeout=15) as response:
            if response.status not in (204, 200):
                raise RuntimeError(f'GitHub dispatch returned HTTP {response.status}')
        record.status = 'running'
        record.log_output = 'GitHub Actions workflow dispatch accepted.'
        record.save(update_fields=['status', 'log_output'])
        messages.success(request, 'Deployment workflow dispatched.')
    except (HTTPError, URLError, RuntimeError) as exc:
        record.status = 'failed'
        record.completed_at = timezone.now()
        record.log_output = str(exc)
        record.save(update_fields=['status', 'completed_at', 'log_output'])
        messages.error(request, f'Dispatch failed: {exc}')
    ActivityLog.objects.create(
        user=request.user,
        action='deployment_triggered' if record.status == 'running' else 'deployment_failed',
        object_type='Deployment',
        object_id=str(record.pk),
        description=record.log_output,
        ip_address=request.META.get('REMOTE_ADDR'),
    )
    return redirect('deployment_manager')


@login_required
def activity_log_list(request):
    if not can_view_settings(request):
        raise Http404
    queryset = ActivityLog.objects.select_related('user').all()
    search = request.GET.get('q', '').strip()
    action = request.GET.get('action', '').strip()
    module = request.GET.get('module', '').strip()
    if search:
        queryset = queryset.filter(
            models.Q(description__icontains=search) |
            models.Q(object_type__icontains=search) |
            models.Q(user__username__icontains=search)
        )
    if action:
        queryset = queryset.filter(action=action)
    if module:
        queryset = queryset.filter(object_type__icontains=module)
    page = Paginator(queryset, 30).get_page(request.GET.get('page'))
    actions = ActivityLog.objects.exclude(action='').values_list('action', flat=True).distinct()
    return render(request, 'dashboard/activity/list.html', {
        'objects': page, 'page': page, 'search': search,
        'action': action, 'module': module, 'actions': actions,
    })


