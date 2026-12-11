import re

from django import template
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe


register = template.Library()


def _article_inline_markup(value):
    rendered = []
    position = 0
    for match in re.finditer(r'\*\*(.+?)\*\*', value):
        rendered.append(conditional_escape(value[position:match.start()]))
        rendered.append(format_html('<strong>{}</strong>', match.group(1)))
        position = match.end()
    rendered.append(conditional_escape(value[position:]))
    return mark_safe(''.join(str(part) for part in rendered))


@register.filter
def article_markup(value):
    if not isinstance(value, str):
        return ''

    rendered = []
    paragraph = []
    list_items = []
    list_tag = None

    def flush_paragraph():
        if paragraph:
            rendered.append(format_html(
                '<p>{}</p>',
                _article_inline_markup(' '.join(paragraph)),
            ))
            paragraph.clear()

    def flush_list():
        nonlocal list_tag
        if list_items:
            items = mark_safe(''.join(map(str, list_items)))
            if list_tag == 'ol':
                rendered.append(format_html('<ol>{}</ol>', items))
            else:
                rendered.append(format_html('<ul>{}</ul>', items))
            list_items.clear()
        list_tag = None

    for raw_line in value.splitlines():
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            flush_list()
        elif line.startswith('### '):
            flush_paragraph()
            flush_list()
            rendered.append(format_html('<h3>{}</h3>', line[4:]))
        elif line.startswith('## '):
            flush_paragraph()
            flush_list()
            rendered.append(format_html('<h2>{}</h2>', line[3:]))
        elif line.startswith('- '):
            flush_paragraph()
            if list_tag != 'ul':
                flush_list()
                list_tag = 'ul'
            list_items.append(format_html(
                '<li>{}</li>',
                _article_inline_markup(line[2:]),
            ))
        else:
            numbered_item = re.match(r'^\d+\.\s+(.+)$', line)
            if numbered_item:
                flush_paragraph()
                if list_tag != 'ol':
                    flush_list()
                    list_tag = 'ol'
                list_items.append(format_html(
                    '<li>{}</li>',
                    _article_inline_markup(numbered_item.group(1)),
                ))
            else:
                flush_list()
                paragraph.append(line)

    flush_paragraph()
    flush_list()
    return mark_safe(''.join(map(str, rendered)))
