import secrets
from pathlib import PurePath

from django import forms
from django.core.exceptions import ValidationError

from .icon_catalog import (
    DEFAULT_ICON_OVERRIDES,
    ICON_CHOICES,
    SITE_ICON_FIELDS,
    resolve_icon_overrides,
)
from .models import ContactInquiry, SiteSettings, default_about_highlights


class IconPickerSelect(forms.Select):
    def __init__(self, attrs=None, choices=()):
        picker_attrs = {'data-icon-picker': 'true', 'class': 'icon-picker-select'}
        if attrs:
            picker_attrs.update(attrs)
        super().__init__(attrs=picker_attrs, choices=choices)


def icon_choices_for_value(value, choices=ICON_CHOICES):
    choice_values = {choice[0] for choice in choices}
    if value and value not in choice_values:
        return [(value, f'{value} (current icon)'), *choices]
    return choices


def contact_captcha_for_request(request, force_new=False):
    if (
        force_new
        or not request.session.get('contact_captcha_answer')
        or not request.session.get('contact_captcha_question')
    ):
        first = secrets.randbelow(8) + 2
        second = secrets.randbelow(8) + 2
        if f'{first} + {second}' == request.session.get('contact_captcha_question'):
            second = 2 if second == 9 else second + 1
        request.session['contact_captcha_answer'] = str(first + second)
        request.session['contact_captcha_question'] = f'{first} + {second}'
    return (
        request.session['contact_captcha_question'],
        request.session['contact_captcha_answer'],
    )


class ContactInquiryForm(forms.ModelForm):
    service_interest = forms.CharField(
        label='Subject',
        max_length=120,
        widget=forms.TextInput(attrs={
            'class': 'contact-input',
            'placeholder': 'How can we help you?',
            'autocomplete': 'off',
            'list': 'contact-service-suggestions',
        }),
    )
    captcha_answer = forms.CharField(
        label='Enter the answer',
        max_length=3,
        widget=forms.TextInput(attrs={
            'class': 'contact-input',
            'placeholder': 'Enter the answer shown above',
            'autocomplete': 'off',
            'inputmode': 'numeric',
        }),
    )
    consent = forms.BooleanField(
        required=True,
        label='I consent to having my inquiry stored for follow-up.',
    )

    class Meta:
        model = ContactInquiry
        fields = [
            'name', 'email', 'phone', 'company', 'service_interest',
            'message', 'consent',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'contact-input',
                'placeholder': 'John Doe',
                'autocomplete': 'name',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'contact-input',
                'placeholder': 'john@company.com',
                'autocomplete': 'email',
            }),
            'phone': forms.TextInput(attrs={
                'class': 'contact-input',
                'placeholder': '+1 (555) 425-1230',
                'autocomplete': 'tel',
            }),
            'company': forms.TextInput(attrs={
                'class': 'contact-input',
                'placeholder': 'Your Company',
                'autocomplete': 'organization',
            }),
            'message': forms.Textarea(attrs={
                'class': 'contact-input',
                'rows': 5,
                'placeholder': 'Tell us about your project, requirements, or any questions you have...',
            }),
        }

    def __init__(self, *args, captcha_answer='', **kwargs):
        super().__init__(*args, **kwargs)
        self.captcha_answer = str(captcha_answer)
        from company_website.services.models import Service

        services = Service.objects.filter(status='published').only('title').order_by('order')
        self.service_suggestions = [
            service.title
            for service in services
            if len(service.title) <= 120
        ]
        if 'AI Consultancy' not in self.service_suggestions:
            self.service_suggestions.append('AI Consultancy')

    def clean_captcha_answer(self):
        submitted = self.cleaned_data['captcha_answer'].strip()
        if not self.captcha_answer or not secrets.compare_digest(
            submitted,
            self.captcha_answer,
        ):
            raise ValidationError('The verification answer is incorrect. Please try again.')
        return submitted


class BrandingImageInput(forms.ClearableFileInput):
    clear_checkbox_label = 'Remove existing image'


class SiteSettingsForm(forms.ModelForm):
    BRANDING_SETTING_FIELDS = (
        'logo_width', 'logo_height', 'logo_max_width',
        'logo_tablet_width', 'logo_tablet_height',
        'logo_mobile_width', 'logo_mobile_height',
        'logo_display_mode', 'logo_alignment', 'logo_vertical_alignment',
        'logo_fit', 'logo_spacing', 'logo_header_background',
        'footer_logo_width', 'footer_logo_height', 'footer_logo_background',
        'header_padding',
    )
    BRANDING_TEXT_FIELDS = ('company_name_image_alt_text',)

    about_highlights = forms.JSONField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 14, 'spellcheck': 'false'}),
        help_text='Edit highlight titles and descriptions here; select each highlight icon using the picker below.',
    )

    class Meta:
        model = SiteSettings
        fields = [
            'company_name', 'tagline', 'logo', 'alternative_logo', 'favicon',
            'logo_alt_text', 'company_name_image', 'company_name_image_alt_text',
            'logo_width', 'logo_height', 'logo_max_width',
            'logo_tablet_width', 'logo_tablet_height',
            'logo_mobile_width', 'logo_mobile_height',
            'logo_alignment', 'logo_vertical_alignment', 'logo_fit',
            'logo_display_mode', 'logo_spacing', 'logo_header_background',
            'footer_logo_width', 'footer_logo_height', 'footer_logo_background',
            'header_padding',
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
            'team_section_heading', 'team_section_description', 'team_section_button_text',
        ]
        widgets = {
            'social_links': forms.Textarea(attrs={'rows': 4}),
            'footer_company_links': forms.Textarea(attrs={'rows': 6, 'spellcheck': 'false'}),
            'footer_service_links': forms.Textarea(attrs={'rows': 6, 'spellcheck': 'false'}),
            'footer_product_links': forms.Textarea(attrs={'rows': 6, 'spellcheck': 'false'}),
            'logo': BrandingImageInput(attrs={'accept': 'image/png,image/jpeg,image/webp'}),
            'alternative_logo': BrandingImageInput(attrs={'accept': 'image/png,image/jpeg,image/webp'}),
            'company_name_image': BrandingImageInput(attrs={'accept': 'image/png,image/jpeg,image/webp'}),
            'favicon': BrandingImageInput(attrs={'accept': 'image/png,image/jpeg,image/webp,image/x-icon,image/gif'}),
            'home_cta_description': forms.Textarea(attrs={'rows': 3}),
            'product_page_description': forms.Textarea(attrs={'rows': 3}),
            'product_cta_description': forms.Textarea(attrs={'rows': 3}),
            'services_page_description': forms.Textarea(attrs={'rows': 3}),
            'services_process_description': forms.Textarea(attrs={'rows': 3}),
            'about_page_description': forms.Textarea(attrs={'rows': 3}),
            'about_partner_description': forms.Textarea(attrs={'rows': 3}),
            'icon_overrides': forms.HiddenInput(),
            'team_page_description': forms.Textarea(attrs={'rows': 3}),
            'team_section_description': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {
            'company_name': 'Company name',
            'tagline': 'Company tagline',
            'logo': 'Primary logo',
            'alternative_logo': 'Secondary logo (optional)',
            'logo_alt_text': 'Logo alternative text',
            'company_name_image': 'Company name image (replaces name text)',
            'company_name_image_alt_text': 'Company name image alternative text',
            'logo_alignment': 'Horizontal logo alignment',
            'logo_vertical_alignment': 'Vertical logo alignment',
            'logo_header_background': 'Header logo background',
            'footer_logo_background': 'Footer logo background',
            'header_padding': 'Header padding (px)',
            'footer_explore_heading': 'Company column heading',
            'footer_projects_heading': 'Products column heading',
            'footer_company_links': 'Company footer links (JSON)',
            'footer_service_links': 'Service footer links (JSON)',
            'footer_product_links': 'Product footer links (JSON)',
            'footer_location_text': 'Footer location',
            'footer_privacy_label': 'Privacy link label',
            'footer_privacy_url': 'Privacy link URL',
            'footer_terms_label': 'Terms link label',
            'footer_terms_url': 'Terms link URL',
            'footer_copyright_text': 'Copyright text',
        }

    def clean_about_highlights(self):
        highlights = self.cleaned_data.get('about_highlights')
        return default_about_highlights() if highlights is None else highlights

    def _clean_brand_image(self, field_name, allowed_extensions, help_text):
        upload = self.files.get(field_name)
        if upload and PurePath(upload.name).suffix.lower() not in allowed_extensions:
            raise ValidationError(help_text)
        return self.cleaned_data[field_name]

    def clean_logo(self):
        return self._clean_brand_image(
            'logo',
            {'.png', '.jpg', '.jpeg', '.webp'},
            'Use a PNG, JPG/JPEG, or WebP logo. SVG uploads are disabled.',
        )

    def clean_alternative_logo(self):
        return self._clean_brand_image(
            'alternative_logo',
            {'.png', '.jpg', '.jpeg', '.webp'},
            'Use a PNG, JPG/JPEG, or WebP logo. SVG uploads are disabled.',
        )

    def clean_company_name_image(self):
        return self._clean_brand_image(
            'company_name_image',
            {'.png', '.jpg', '.jpeg', '.webp'},
            'Use a PNG, JPG/JPEG, or WebP wordmark. SVG uploads are disabled.',
        )

    def clean_favicon(self):
        return self._clean_brand_image(
            'favicon',
            {'.png', '.jpg', '.jpeg', '.webp', '.ico', '.gif'},
            'Use a PNG, JPG/JPEG, WebP, ICO, or GIF favicon.',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in self.BRANDING_SETTING_FIELDS:
            self.fields[field_name].required = False

        stored_icons = self.initial.get('icon_overrides')
        if stored_icons is None and self.instance and self.instance.pk:
            stored_icons = self.instance.icon_overrides
        if not isinstance(stored_icons, dict):
            stored_icons = DEFAULT_ICON_OVERRIDES
        stored_icons = resolve_icon_overrides(stored_icons)

        for key, label in SITE_ICON_FIELDS:
            field_name = f'site_icon_{key}'
            value = stored_icons.get(key, DEFAULT_ICON_OVERRIDES[key])
            self.fields[field_name] = forms.ChoiceField(
                label=label,
                choices=icon_choices_for_value(value),
                required=False,
                initial=value,
                widget=IconPickerSelect(),
            )

        highlight_values = self.initial.get('about_highlights')
        if highlight_values is None and self.instance and self.instance.pk:
            highlight_values = self.instance.about_highlights
        if not isinstance(highlight_values, list):
            highlight_values = default_about_highlights()
        for index in range(8):
            value = (
                highlight_values[index].get('icon', '✦')
                if index < len(highlight_values) and isinstance(highlight_values[index], dict)
                else '✦'
            )
            self.fields[f'about_highlight_icon_{index}'] = forms.ChoiceField(
                label=f'About highlight {index + 1}',
                choices=icon_choices_for_value(value),
                required=False,
                initial=value,
                widget=IconPickerSelect(),
            )

    def clean(self):
        cleaned_data = super().clean()
        settings_model = self._meta.model
        for field_name in self.BRANDING_SETTING_FIELDS:
            if field_name not in self.data or cleaned_data.get(field_name) in ('', None):
                if self.instance.pk:
                    cleaned_data[field_name] = getattr(self.instance, field_name)
                else:
                    cleaned_data[field_name] = settings_model._meta.get_field(field_name).get_default()
        for field_name in self.BRANDING_TEXT_FIELDS:
            if field_name not in self.data and self.instance.pk:
                cleaned_data[field_name] = getattr(self.instance, field_name)

        stored_icons = self.initial.get('icon_overrides')
        if stored_icons is None and self.instance and self.instance.pk:
            stored_icons = self.instance.icon_overrides
        if not isinstance(stored_icons, dict):
            stored_icons = DEFAULT_ICON_OVERRIDES
        stored_icons = resolve_icon_overrides(stored_icons)
        cleaned_data['icon_overrides'] = {
            key: (
                cleaned_data.get(f'site_icon_{key}')
                or stored_icons.get(key)
                or DEFAULT_ICON_OVERRIDES[key]
            )
            for key, _ in SITE_ICON_FIELDS
        }

        highlights = cleaned_data.get('about_highlights')
        if isinstance(highlights, list):
            for index, item in enumerate(highlights[:8]):
                if isinstance(item, dict):
                    item['icon'] = (
                        cleaned_data.get(f'about_highlight_icon_{index}')
                        or item.get('icon')
                        or '✦'
                    )
            cleaned_data['about_highlights'] = highlights

        max_size = 5 * 1024 * 1024
        for field_name in ('logo', 'alternative_logo', 'company_name_image', 'favicon'):
            upload = self.files.get(field_name)
            if upload and upload.size > max_size:
                self.add_error(field_name, 'Image files must be 5 MB or smaller.')
        return cleaned_data


class ContactManagerForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = [
            'contact_page_hero_visible', 'contact_page_eyebrow',
            'contact_page_heading', 'contact_page_heading_accent',
            'contact_page_description', 'contact_information_heading',
            'contact_email', 'phone_number', 'office_address',
            'contact_phone_label', 'contact_email_label',
            'contact_location_label', 'contact_hours_label',
            'contact_hours_details', 'contact_map_visible',
            'contact_map_embed_url', 'contact_message_heading',
            'contact_captcha_label', 'contact_submit_button_text',
        ]
        widgets = {
            'contact_page_description': forms.Textarea(attrs={'rows': 3}),
            'office_address': forms.Textarea(attrs={'rows': 3}),
            'contact_hours_details': forms.Textarea(attrs={'rows': 3}),
        }
