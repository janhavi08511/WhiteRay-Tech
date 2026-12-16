import re

from django import template
from django.utils.html import format_html


register = template.Library()

_FIT_VALUES = {'cover', 'contain', 'original'}
_ASPECT_VALUES = {'original': '', '1-1': '1 / 1', '4-3': '4 / 3', '16-9': '16 / 9'}
_HORIZONTAL_POSITIONS = {'left': 0, 'center': 50, 'right': 100}
_VERTICAL_POSITIONS = {'top': 0, 'center': 50, 'bottom': 100}


def _setting(settings, name, default=None):
    if isinstance(settings, dict):
        return settings.get(name, default)
    return getattr(settings, name, default)


@register.simple_tag
def image_display_style(settings=None):
    fit = _setting(settings, 'image_fit', 'cover')
    if fit not in _FIT_VALUES:
        fit = 'cover'
    if fit == 'original':
        fit = 'contain'

    horizontal = _setting(settings, 'image_horizontal_alignment')
    vertical = _setting(settings, 'image_vertical_alignment')
    position = _setting(settings, 'image_position', 'center')
    if position in _HORIZONTAL_POSITIONS:
        horizontal = position
    if position in _VERTICAL_POSITIONS:
        vertical = position
    horizontal = horizontal or 'center'
    vertical = vertical or 'center'
    x = _setting(settings, 'image_position_x')
    y = _setting(settings, 'image_position_y')
    x = x if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 100 else _HORIZONTAL_POSITIONS.get(horizontal, 50)
    y = y if isinstance(y, int) and not isinstance(y, bool) and 0 <= y <= 100 else _VERTICAL_POSITIONS.get(vertical, 50)
    declarations = [
        'display:block',
        'max-width:100%',
        f'object-fit:{fit}',
        f'object-position:{x}% {y}%',
    ]

    aspect = _ASPECT_VALUES.get(_setting(settings, 'image_aspect_ratio', 'original'))
    if aspect:
        declarations.append(f'aspect-ratio:{aspect}')
    for name, css_name in (('image_width', 'width'), ('image_height', 'height')):
        dimension = _setting(settings, name)
        if isinstance(dimension, int) and not isinstance(dimension, bool) and 0 < dimension <= 2400:
            declarations.append(f'{css_name}:{dimension}px')
    radius = _setting(settings, 'image_border_radius')
    if isinstance(radius, int) and not isinstance(radius, bool) and 0 <= radius <= 200:
        declarations.append(f'border-radius:{radius}px')
    background = _setting(settings, 'image_background_color', '')
    if isinstance(background, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', background):
        declarations.append(f'background-color:{background}')

    return format_html('{}', ';'.join(declarations))


@register.simple_tag
def image_frame_style(settings=None):
    declarations = ['max-width:100%']
    aspect = _ASPECT_VALUES.get(_setting(settings, 'image_aspect_ratio', 'original'))
    width = _setting(settings, 'image_width')
    height = _setting(settings, 'image_height')
    if aspect:
        declarations.append(f'aspect-ratio:{aspect}')
        if not height:
            declarations.append('height:auto')
    for name, value in (('width', width), ('height', height)):
        if isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 2400:
            declarations.append(f'{name}:{value}px')
    radius = _setting(settings, 'image_border_radius')
    if isinstance(radius, int) and not isinstance(radius, bool) and 0 <= radius <= 200:
        declarations.append(f'border-radius:{radius}px')
    background = _setting(settings, 'image_background_color', '')
    if isinstance(background, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', background):
        declarations.append(f'background-color:{background}')
    return format_html('{}', ';'.join(declarations))
