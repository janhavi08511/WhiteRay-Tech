from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
from django.core.exceptions import ValidationError
from urllib.parse import urlsplit

from .icon_catalog import DEFAULT_ICON_OVERRIDES, ICON_CHOICES

def validate_site_url(value):
    value = str(value or '').strip()
    if not value:
        return
    if any(ord(char) < 32 for char in value):
        raise ValidationError('Use a local path or HTTPS URL.')
    if value.startswith('/') and not value.startswith('//') and '\\' not in value:
        return
    parsed = urlsplit(value)
    if parsed.scheme == 'https' and parsed.netloc and not parsed.username and not parsed.password:
        return
    raise ValidationError('Use a local path or HTTPS URL.')


def default_footer_company_links():
    return [
        {'label': 'About Us', 'url': '/about/'},
        {'label': 'Our Team', 'url': '/team/'},
        {'label': 'Contact', 'url': '/contact/'},
    ]


def default_footer_service_links():
    return [
        {'label': 'AI Consultancy', 'url': '/services/ai-consultancy-custom-solution-design/'},
        {'label': 'Document Intelligence', 'url': '/services/document-intelligence-automated-data-extraction/'},
        {'label': 'Workflow Automation', 'url': '/services/ai-agents-workflow-automation/'},
    ]


def default_footer_product_links():
    return [
        {'label': 'Jigyasa', 'url': '/products/jigyasa/'},
        {'label': 'Vyavastha', 'url': '/products/vyavastha/'},
        {'label': 'Pravartak ERP', 'url': '/products/pravartak-erp/'},
    ]


def validate_footer_links(value):
    if not isinstance(value, list) or len(value) > 8:
        raise ValidationError('Enter a list of no more than 8 footer links.')
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f'Footer link {index} must be an object.')
        label = item.get('label')
        url = item.get('url')
        if not isinstance(label, str) or not label.strip() or len(label) > 80:
            raise ValidationError(f'Footer link {index} needs a label of 80 characters or fewer.')
        if not isinstance(url, str) or not url.strip() or len(url) > 300:
            raise ValidationError(f'Footer link {index} needs a URL of 300 characters or fewer.')
        validate_site_url(url)


def validate_footer_company_links(value):
    validate_footer_links(value)


def validate_contact_map_embed_url(value):
    value = str(value or '').strip()
    if not value:
        return
    parsed = urlsplit(value)
    if (
        parsed.scheme == 'https'
        and parsed.hostname in {'google.com', 'www.google.com', 'maps.google.com'}
        and parsed.path.startswith('/maps')
        and not parsed.username
        and not parsed.password
    ):
        return
    raise ValidationError('Use a Google Maps HTTPS embed URL.')


def default_icon_overrides():
    return DEFAULT_ICON_OVERRIDES.copy()


def validate_icon_overrides(value):
    if not isinstance(value, dict):
        raise ValidationError('Icon settings must be an object.')
    allowed_icons = {icon for icon, _ in ICON_CHOICES}
    for key, icon in value.items():
        if (
            key not in DEFAULT_ICON_OVERRIDES
            or not isinstance(icon, str)
            or icon not in allowed_icons
        ):
            raise ValidationError(f'Unsupported icon setting: {key}.')


def validate_flaticon_attribution_url(value):
    parsed = urlsplit(str(value or '').strip())
    hostname = (parsed.hostname or '').lower()
    if (
        parsed.scheme == 'https'
        and (hostname == 'flaticon.com' or hostname.endswith('.flaticon.com'))
        and not parsed.username
        and not parsed.password
    ):
        return
    raise ValidationError('Use the HTTPS link to the Flaticon icon or creator page.')


def validate_animated_gif(value):
    if not str(getattr(value, 'name', '')).lower().endswith('.gif'):
        raise ValidationError('Upload an animated GIF downloaded from Flaticon.')
    if value.size > 5 * 1024 * 1024:
        raise ValidationError('Animated icons must be 5 MB or smaller.')

    from PIL import Image, UnidentifiedImageError

    try:
        image = Image.open(value)
        if image.format != 'GIF' or getattr(image, 'n_frames', 1) < 2:
            raise ValidationError('Upload an animated GIF with at least two frames.')
        image.verify()
    except (OSError, UnidentifiedImageError) as exc:
        raise ValidationError('Upload a valid animated GIF.') from exc
    finally:
        value.seek(0)


def default_about_highlights():
    return [
        {
            'icon': '◎',
            'title': 'AI-Powered Expertise',
            'description': 'Our team of AI specialists, ML engineers, and developers bring cutting-edge expertise in artificial intelligence, machine learning, and intelligent automation solutions.',
        },
        {
            'icon': '✦',
            'title': 'Client-Centric Innovation',
            'description': 'Your success is our mission. We collaborate closely to understand your challenges and deliver AI-driven solutions that transform your business operations.',
        },
        {
            'icon': '◇',
            'title': 'Future-Ready Technology',
            'description': 'We stay at the forefront of AI and emerging technologies, delivering intelligent solutions that evolve with your business needs.',
        },
        {
            'icon': '✓',
            'title': 'Quality & Reliability',
            'description': 'Our commitment to excellence ensures every solution meets the highest standards of performance, security, and scalability.',
        },
    ]


def validate_about_highlights(value):
    if not isinstance(value, list) or len(value) > 8:
        raise ValidationError('Enter a list of no more than 8 highlight cards.')
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f'Highlight {index} must be an object.')
        title = item.get('title')
        description = item.get('description')
        icon = item.get('icon')
        if not isinstance(title, str) or not title.strip():
            raise ValidationError(f'Highlight {index} needs a title.')
        if len(title) > 100:
            raise ValidationError(f'Highlight {index} title must be 100 characters or fewer.')
        if not isinstance(description, str) or len(description) > 350:
            raise ValidationError(f'Highlight {index} description must be 350 characters or fewer.')
        if not isinstance(icon, str) or len(icon) > 24:
            raise ValidationError(f'Highlight {index} icon must be 24 characters or fewer.')


class SiteSettings(models.Model):
    LOGO_DISPLAY_CHOICES = [
        ('image_and_name', 'Image and company name'),
        ('image_only', 'Image only'),
        ('text_only', 'Text only'),
    ]
    LOGO_FIT_CHOICES = [
        ('contain', 'Contain (no crop)'),
        ('cover', 'Cover'),
        ('original', 'Original proportions'),
    ]
    LOGO_ALIGNMENT_CHOICES = [
        ('left', 'Left'),
        ('center', 'Center'),
        ('right', 'Right'),
    ]
    LOGO_VERTICAL_ALIGNMENT_CHOICES = [
        ('top', 'Top'),
        ('center', 'Center'),
        ('bottom', 'Bottom'),
    ]
    LOGO_BACKGROUND_CHOICES = [
        ('transparent', 'Transparent'),
        ('light', 'Light'),
        ('dark', 'Dark'),
    ]

    company_name = models.CharField(max_length=160, default='WhiteRay Technologies', blank=True)
    tagline = models.CharField(max_length=220, blank=True)
    logo = models.ImageField(
        upload_to='brand/',
        blank=True,
        help_text='PNG, JPG/JPEG, or WebP, up to 5 MB. SVG is not accepted.',
    )
    alternative_logo = models.ImageField(
        upload_to='brand/',
        blank=True,
        help_text='Optional footer logo: PNG, JPG/JPEG, or WebP, up to 5 MB. SVG is not accepted.',
    )
    favicon = models.ImageField(
        upload_to='brand/',
        blank=True,
    )
    logo_alt_text = models.CharField(
        max_length=200,
        blank=True,
        help_text='Accessible description for the logo. Defaults to the company name.',
    )
    company_name_image = models.ImageField(
        upload_to='brand/',
        blank=True,
        help_text='Optional wordmark image shown instead of the company-name text. PNG, JPG/JPEG, or WebP; up to 5 MB. SVG is not accepted.',
    )
    company_name_image_alt_text = models.CharField(
        max_length=200,
        blank=True,
        help_text='Accessible description for the wordmark image. Defaults to the company name.',
    )
    logo_width = models.PositiveSmallIntegerField(
        default=176,
        validators=[MinValueValidator(40), MaxValueValidator(320)],
        verbose_name='Desktop logo width',
    )
    logo_height = models.PositiveSmallIntegerField(
        default=48,
        validators=[MinValueValidator(20), MaxValueValidator(120)],
        verbose_name='Desktop logo height',
    )
    logo_max_width = models.PositiveSmallIntegerField(
        default=320,
        validators=[MinValueValidator(40), MaxValueValidator(640)],
    )
    logo_tablet_width = models.PositiveSmallIntegerField(
        default=156,
        validators=[MinValueValidator(40), MaxValueValidator(320)],
    )
    logo_tablet_height = models.PositiveSmallIntegerField(
        default=42,
        validators=[MinValueValidator(20), MaxValueValidator(120)],
    )
    logo_mobile_width = models.PositiveSmallIntegerField(
        default=128,
        validators=[MinValueValidator(40), MaxValueValidator(280)],
    )
    logo_mobile_height = models.PositiveSmallIntegerField(
        default=36,
        validators=[MinValueValidator(20), MaxValueValidator(100)],
    )
    logo_display_mode = models.CharField(
        max_length=20, choices=LOGO_DISPLAY_CHOICES, default='image_and_name'
    )
    logo_alignment = models.CharField(
        max_length=6,
        choices=LOGO_ALIGNMENT_CHOICES,
        default='left',
        help_text='Horizontal position of the brand within the desktop header.',
    )
    logo_vertical_alignment = models.CharField(
        max_length=6,
        choices=LOGO_VERTICAL_ALIGNMENT_CHOICES,
        default='center',
    )
    logo_fit = models.CharField(max_length=8, choices=LOGO_FIT_CHOICES, default='contain')
    logo_spacing = models.PositiveSmallIntegerField(
        default=12,
        validators=[MinValueValidator(0), MaxValueValidator(64)],
        help_text='Space in pixels between the logo image and company text.',
    )
    logo_header_background = models.CharField(
        max_length=12,
        choices=LOGO_BACKGROUND_CHOICES,
        default='transparent',
    )
    footer_logo_width = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(40), MaxValueValidator(320)],
        verbose_name='Footer logo width (px)',
        help_text='Leave blank to use the header logo width.',
    )
    footer_logo_height = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(20), MaxValueValidator(120)],
        verbose_name='Footer logo height (px)',
        help_text='Leave blank to use the header logo height.',
    )
    footer_logo_background = models.CharField(
        max_length=12,
        choices=LOGO_BACKGROUND_CHOICES,
        blank=True,
        default='',
        help_text='Choose transparent, light, or dark. Leave blank to keep the current footer background behavior.',
    )
    header_padding = models.PositiveSmallIntegerField(
        default=8,
        validators=[MinValueValidator(0), MaxValueValidator(80)],
        help_text='Vertical header padding in pixels.',
    )
    contact_email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=40, blank=True)
    office_address = models.TextField(blank=True)
    contact_page_hero_visible = models.BooleanField(
        default=True,
        verbose_name='Show Contact page introduction',
    )
    contact_page_eyebrow = models.CharField(max_length=80, default='GET IN TOUCH', blank=True)
    contact_page_heading = models.CharField(
        max_length=160,
        default="Let's Build Your",
        blank=True,
    )
    contact_page_heading_accent = models.CharField(
        max_length=120,
        default='Next Solution',
        blank=True,
    )
    contact_page_description = models.CharField(
        max_length=500,
        default="Ready to transform your ideas into reality? Connect with our expert team and let's discuss how we can accelerate your digital transformation journey.",
        blank=True,
    )
    contact_information_heading = models.CharField(
        max_length=120,
        default='Contact Information',
        blank=True,
    )
    contact_message_heading = models.CharField(
        max_length=120,
        default='Send Us a Message',
        blank=True,
    )
    contact_phone_label = models.CharField(max_length=80, default='Phone', blank=True)
    contact_email_label = models.CharField(max_length=80, default='Email', blank=True)
    contact_location_label = models.CharField(max_length=80, default='Location', blank=True)
    contact_hours_label = models.CharField(max_length=80, default='Working Hours', blank=True)
    contact_hours_details = models.TextField(
        default='Mon-Fri: 9AM-6PM\nSaturday: 9AM-2PM',
        blank=True,
    )
    contact_map_visible = models.BooleanField(default=True, verbose_name='Show Contact page map')
    contact_map_embed_url = models.CharField(
        max_length=500,
        blank=True,
        validators=[validate_contact_map_embed_url],
        help_text='Optional Google Maps embed URL. Leave blank to search using the office address.',
    )
    contact_captcha_label = models.CharField(
        max_length=80,
        default='Security Verification',
        blank=True,
    )
    contact_submit_button_text = models.CharField(
        max_length=80,
        default='Send Message',
        blank=True,
    )
    social_links = models.JSONField(default=dict, blank=True)
    icon_overrides = models.JSONField(
        default=default_icon_overrides,
        blank=True,
        validators=[validate_icon_overrides],
        help_text='Choose icons for decorative and interface elements throughout the website.',
    )
    header_notice = models.CharField(max_length=220, blank=True)
    header_cta_text = models.CharField(max_length=80, default='Let’s talk', blank=True)
    header_cta_url = models.CharField(max_length=300, default='/contact/', blank=True, validators=[validate_site_url])
    footer_text = models.CharField(max_length=300, blank=True)
    footer_description_visible = models.BooleanField(default=False, verbose_name='Show footer description')
    footer_explore_heading = models.CharField(max_length=80, default='Company', blank=True)
    footer_services_heading = models.CharField(max_length=80, default='Services', blank=True)
    footer_projects_heading = models.CharField(max_length=80, default='Products', blank=True)
    footer_contact_heading = models.CharField(max_length=80, default='Contact', blank=True)
    footer_company_links = models.JSONField(
        default=default_footer_company_links,
        blank=True,
        validators=[validate_footer_company_links],
        help_text='Enter a JSON list of up to 8 objects, each with a label and a local path or HTTPS URL.',
    )
    footer_service_links = models.JSONField(
        default=default_footer_service_links,
        blank=True,
        validators=[validate_footer_links],
        help_text='Edit the service link labels and URLs shown in the footer.',
    )
    footer_product_links = models.JSONField(
        default=default_footer_product_links,
        blank=True,
        validators=[validate_footer_links],
        help_text='Edit the product link labels and URLs shown in the footer.',
    )
    footer_location_text = models.CharField(max_length=180, default='Nashik, Maharashtra, India', blank=True)
    footer_privacy_label = models.CharField(max_length=80, default='Privacy Policy', blank=True)
    footer_privacy_url = models.CharField(
        max_length=300,
        blank=True,
        validators=[validate_site_url],
        help_text='Leave blank to show the label without a link.',
    )
    footer_terms_label = models.CharField(max_length=80, default='Terms of Service', blank=True)
    footer_terms_url = models.CharField(
        max_length=300,
        blank=True,
        validators=[validate_site_url],
        help_text='Leave blank to show the label without a link.',
    )
    footer_copyright_text = models.CharField(max_length=180, default='All rights reserved.', blank=True)
    website_description = models.CharField(max_length=500, blank=True)
    home_cta_visible = models.BooleanField(default=True, verbose_name='Show homepage CTA')
    home_cta_eyebrow = models.CharField(max_length=80, default='Start a conversation', blank=True)
    home_cta_heading = models.CharField(max_length=220, default='Let’s build something intelligent together.', blank=True)
    home_cta_description = models.CharField(max_length=500, default='Get in touch to discuss your next project.', blank=True)
    home_cta_button_text = models.CharField(max_length=80, default='Contact us', blank=True)
    home_cta_button_url = models.CharField(
        max_length=300,
        default='/contact/',
        blank=True,
        validators=[validate_site_url],
    )
    product_page_hero_visible = models.BooleanField(default=True, verbose_name='Show Products page introduction')
    product_page_eyebrow = models.CharField(max_length=80, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    product_page_heading = models.CharField(max_length=220, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    product_page_description = models.CharField(max_length=500, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    product_card_category_fallback = models.CharField(max_length=100, default='AI/ML Solution', blank=True)
    product_card_action_text = models.CharField(max_length=80, default='View Details', blank=True)
    product_detail_category_label = models.CharField(max_length=80, default='Product', blank=True)
    product_detail_features_heading = models.CharField(max_length=100, default='Key details', blank=True)
    product_detail_technologies_heading = models.CharField(max_length=100, default='Technologies', blank=True)
    product_detail_demo_button_text = models.CharField(max_length=80, default='Visit project', blank=True)
    product_detail_documentation_button_text = models.CharField(max_length=80, default='Documentation', blank=True)
    product_cta_visible = models.BooleanField(default=True, verbose_name='Show product CTA')
    product_cta_eyebrow = models.CharField(max_length=80, default="LET'S BUILD TOGETHER", blank=True)
    product_cta_heading = models.CharField(max_length=220, default='Ready to Build the Future?', blank=True)
    product_cta_description = models.CharField(
        max_length=500,
        default="Join the AI revolution with our cutting-edge solutions. Let's transform your business with intelligent technology and innovative approaches.",
        blank=True,
    )
    product_cta_button_text = models.CharField(max_length=80, default='Launch Your Project', blank=True)
    product_cta_button_url = models.CharField(
        max_length=300,
        default='/contact/',
        blank=True,
        validators=[validate_site_url],
    )
    services_page_hero_visible = models.BooleanField(default=True, verbose_name='Show Services page introduction')
    services_page_eyebrow = models.CharField(max_length=80, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    services_page_heading = models.CharField(max_length=220, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    services_page_description = models.CharField(max_length=500, blank=True, default='', help_text='Leave blank to use imported content or the website default.')
    services_process_visible = models.BooleanField(
        default=True,
        verbose_name='Show development process section',
        help_text='Controls the process section on the homepage and Services page.',
    )
    services_process_eyebrow = models.CharField(max_length=80, default='OUR PROCESS', blank=True)
    services_process_heading = models.CharField(max_length=220, default='Proven Development Process', blank=True)
    services_process_description = models.CharField(
        max_length=500,
        default='',
        blank=True,
    )
    about_page_hero_visible = models.BooleanField(default=True, verbose_name='Show About page introduction')
    about_page_eyebrow = models.CharField(max_length=80, default='ABOUT COMPANY', blank=True)
    about_page_heading = models.CharField(max_length=220, default='Why Choose WhiteRays Technologies?', blank=True)
    about_page_description = models.CharField(
        max_length=500,
        default='We bring together thoughtful engineering, practical AI, and a close partnership with every client.',
        blank=True,
    )
    about_trust_section_visible = models.BooleanField(default=True, verbose_name='Show About trust and highlights section')
    about_partner_heading = models.CharField(max_length=160, default='Trusted AI Partner', blank=True)
    about_partner_since = models.CharField(max_length=80, default='Since 2023', blank=True)
    about_partner_description = models.CharField(
        max_length=500,
        default='In the fast-evolving landscape of AI and technology, we stand as pioneers of innovation, ready to transform your ideas into intelligent, scalable, and future-proof solutions.',
        blank=True,
    )
    about_highlights = models.JSONField(
        default=default_about_highlights,
        blank=True,
        validators=[validate_about_highlights],
        help_text='Edit this list of highlight cards as JSON. Each item supports icon, title, and description.',
    )
    about_page_cta_visible = models.BooleanField(default=True, verbose_name='Show About page button')
    about_page_cta_text = models.CharField(max_length=80, default='Learn More About Us', blank=True)
    about_page_cta_url = models.CharField(
        max_length=300,
        default='/about/#about-details',
        blank=True,
        validators=[validate_site_url],
    )
    team_page_hero_visible = models.BooleanField(default=True, verbose_name='Show Team page introduction')
    team_page_eyebrow = models.CharField(max_length=80, default='OUR TEAM', blank=True)
    team_page_heading = models.CharField(max_length=220, default='Meet Our Expert Team', blank=True)
    team_page_description = models.CharField(
        max_length=500,
        default='Meet the people combining technology, creativity, and care to build dependable digital solutions.',
        blank=True,
    )
    team_page_cta_text = models.CharField(max_length=80, default='The Team', blank=True)
    team_page_cta_url = models.CharField(
        max_length=300,
        default='/team/#team-members',
        blank=True,
        validators=[validate_site_url],
    )
    team_section_visible = models.BooleanField(default=True, verbose_name='Show Team member cards')
    team_section_eyebrow = models.CharField(max_length=80, default='OUR TEAM', blank=True)
    team_section_heading = models.CharField(max_length=220, default='Our Amazing Team', blank=True)
    team_section_description = models.CharField(
        max_length=500,
        default='A diverse group of specialists bringing experience across technology, design, and business.',
        blank=True,
    )
    team_section_button_text = models.CharField(max_length=80, default='Meet the team', blank=True)


class AnimatedSiteIcon(models.Model):
    PLACEMENT_CHOICES = [
        ('home_about', 'Homepage About section'),
        ('about_page_hero', 'About page heading'),
        ('services_heading', 'Services page heading'),
        ('clients_heading', 'Clients section heading'),
        ('partners_heading', 'Partners section heading'),
        ('process_step_1', 'Process step 1 — Discovery'),
        ('process_step_2', 'Process step 2 — Strategy'),
        ('process_step_3', 'Process step 3 — Development'),
        ('process_step_4', 'Process step 4 — Quality Assurance'),
        ('process_step_5', 'Process step 5 — Delivery'),
    ]

    placement = models.CharField(
        max_length=32,
        choices=PLACEMENT_CHOICES,
        unique=True,
    )
    file = models.ImageField(
        upload_to='animated_icons/',
        validators=[validate_animated_gif],
    )
    attribution_text = models.CharField(
        max_length=180,
        help_text='Enter the exact creator credit required by the Flaticon license.',
    )
    attribution_url = models.URLField(
        max_length=500,
        validators=[validate_flaticon_attribution_url],
        help_text='Link to the Flaticon icon or creator page.',
    )
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ('placement',)
        verbose_name = 'animated site icon'
        verbose_name_plural = 'animated site icons'

    def __str__(self):
        return self.get_placement_display()


class ContactInquiry(models.Model):
    STATUS_CHOICES = [
        ('new', 'New'),
        ('reviewed', 'Reviewed'),
        ('closed', 'Closed'),
    ]

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    company = models.CharField(max_length=160, blank=True)
    service_interest = models.CharField(max_length=120)
    message = models.TextField()
    consent = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='new')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.name} - {self.service_interest}'
