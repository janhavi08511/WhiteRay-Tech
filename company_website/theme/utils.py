import re

from .models import FONT_STACKS


DEFAULT_CSS_VARIABLES = {
    'brand-primary': '#2563eb',
    'brand-deep': '#123d78',
    'brand-sky': '#38bdf8',
    'brand-dark': '#071b3a',
    'brand-light': '#e0f2fe',
    'surface': '#ffffff',
    'text-primary': '#0f172a',
    'text-secondary': '#475569',
    'border-color': '#dbe5f0',
    'button-color': '#2563eb',
    'button-hover': '#1d4ed8',
    'font-body': 'Inter, system-ui, sans-serif',
    'font-heading': 'Inter, system-ui, sans-serif',
    'heading-weight': '700',
    'body-weight': '400',
    'base-font-size': '16px',
    'heading-scale': '1.15',
    'line-height': '1.6',
    'content-width': '1240px',
    'section-space': '88px',
    'container-padding': '24px',
    'card-radius': '16px',
    'button-radius': '10px',
    'header-height': '80px',
    'shadow-strength': '0.08',
}


def theme_css_variables(theme):
    variables = DEFAULT_CSS_VARIABLES.copy()
    if not theme:
        return variables

    color_fields = {
        'primary_color': 'brand-primary',
        'secondary_color': 'brand-deep',
        'accent_color': 'brand-sky',
        'dark_background_color': 'brand-dark',
        'light_background_color': 'brand-light',
        'background_color': 'surface',
        'text_color': 'text-primary',
        'secondary_text_color': 'text-secondary',
        'border_color': 'border-color',
        'button_color': 'button-color',
        'button_hover_color': 'button-hover',
    }
    for field_name, variable_name in color_fields.items():
        value = getattr(theme, field_name, '')
        if re.fullmatch(r'#[0-9a-fA-F]{6}', value or ''):
            variables[variable_name] = value

    for field_name, variable_name in (
        ('font_family', 'font-body'),
        ('heading_font_family', 'font-heading'),
    ):
        value = getattr(theme, field_name, '')
        if value in FONT_STACKS:
            variables[variable_name] = value

    numeric_fields = {
        'heading_weight': ('heading-weight', 400, 900, ''),
        'body_weight': ('body-weight', 300, 700, ''),
        'base_font_size': ('base-font-size', 14, 20, 'px'),
        'content_max_width': ('content-width', 960, 1600, 'px'),
        'section_spacing': ('section-space', 40, 160, 'px'),
        'container_padding': ('container-padding', 12, 48, 'px'),
        'card_radius': ('card-radius', 0, 32, 'px'),
        'button_radius': ('button-radius', 0, 24, 'px'),
        'header_height': ('header-height', 60, 112, 'px'),
    }
    for field_name, (variable_name, minimum, maximum, unit) in numeric_fields.items():
        value = getattr(theme, field_name, minimum)
        if isinstance(value, int) and minimum <= value <= maximum:
            variables[variable_name] = f'{value}{unit}'

    for field_name, variable_name, minimum, maximum in (
        ('heading_scale', 'heading-scale', 1.0, 1.35),
        ('line_height', 'line-height', 1.2, 2.0),
    ):
        value = getattr(theme, field_name, None)
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            continue
        if minimum <= numeric_value <= maximum:
            variables[variable_name] = f'{numeric_value:g}'
            if field_name == 'heading_scale':
                for level, base_min, base_max, fluid_step in (
                    ('h1', 2.5, 4.8, 2.5),
                    ('h2', 1.8, 3.0, 1.4),
                    ('h3', 1.2, 1.65, 0.55),
                ):
                    variables[f'{level}-min'] = f'{base_min * numeric_value:g}rem'
                    variables[f'{level}-max'] = f'{base_max * numeric_value:g}rem'
                    variables[f'{level}-fluid'] = f'{fluid_step * numeric_value:g}vw'

    shadow_strength = {
        'none': '0',
        'subtle': '0.06',
        'medium': '0.12',
        'strong': '0.2',
    }.get(getattr(theme, 'shadow_intensity', ''), '0.06')
    variables['shadow-strength'] = shadow_strength
    return variables
