from django import forms

from .models import FONT_STACKS, ThemeSettings


THEME_FORM_FIELDS = (
    'name',
    'appearance',
    'primary_color',
    'secondary_color',
    'accent_color',
    'dark_background_color',
    'light_background_color',
    'background_color',
    'text_color',
    'secondary_text_color',
    'border_color',
    'button_color',
    'button_hover_color',
    'font_family',
    'heading_font_family',
    'heading_weight',
    'body_weight',
    'base_font_size',
    'heading_scale',
    'line_height',
    'content_max_width',
    'section_spacing',
    'container_padding',
    'card_radius',
    'button_radius',
    'header_height',
    'footer_layout_style',
    'animations_enabled',
    'gradients_enabled',
    'hover_transitions_enabled',
    'shadow_intensity',
    'background_pattern_style',
)

COLOR_FIELDS = {
    'primary_color',
    'secondary_color',
    'accent_color',
    'dark_background_color',
    'light_background_color',
    'background_color',
    'text_color',
    'secondary_text_color',
    'border_color',
    'button_color',
    'button_hover_color',
}


class ThemeSettingsForm(forms.ModelForm):
    class Meta:
        model = ThemeSettings
        fields = THEME_FORM_FIELDS
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'off'}),
            'font_family': forms.Select(choices=[(font, font) for font in FONT_STACKS]),
            'heading_font_family': forms.Select(choices=[(font, font) for font in FONT_STACKS]),
            'heading_scale': forms.NumberInput(attrs={'min': '1.00', 'max': '1.35', 'step': '0.05'}),
            'line_height': forms.NumberInput(attrs={'min': '1.20', 'max': '2.00', 'step': '0.05'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in COLOR_FIELDS:
            self.fields[field_name].widget = forms.TextInput(attrs={
                'type': 'color',
                'class': 'theme-color-input',
                'aria-label': self.fields[field_name].label,
            })
        for field_name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'theme-field-input')
