from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from company_website.activity_logs.models import ActivityLog

from .forms import COLOR_FIELDS, THEME_FORM_FIELDS, ThemeSettingsForm
from .models import ThemeSettings


def _can_manage_theme(user):
    return (
        user.is_authenticated
        and user.is_active
        and user.is_superuser
        and bool(settings.CMS_ADMIN_PASSWORD)
        and user.username == settings.CMS_ADMIN_USERNAME
    )


def _require_theme_admin(request):
    if not _can_manage_theme(request.user):
        raise Http404


def _record_activity(request, action, theme, description):
    ActivityLog.objects.create(
        user=request.user,
        action=action,
        object_type='ThemeSettings',
        object_id=str(theme.pk),
        description=description,
        ip_address=request.META.get('REMOTE_ADDR'),
    )


@login_required
def theme_manager(request):
    _require_theme_admin(request)
    return render(request, 'dashboard/theme/list.html', {
        'active_theme': ThemeSettings.objects.filter(active=True).first(),
        'draft_themes': ThemeSettings.objects.filter(active=False),
    })


@login_required
def theme_edit(request, pk=None):
    _require_theme_admin(request)
    instance = None
    initial = {}
    if pk is not None:
        instance = get_object_or_404(ThemeSettings, pk=pk, active=False)
    elif request.method != 'POST' and request.GET.get('copy_active') == '1':
        active_theme = ThemeSettings.objects.filter(active=True).first()
        if active_theme:
            initial = {
                field_name: getattr(active_theme, field_name)
                for field_name in THEME_FORM_FIELDS
                if field_name != 'name'
            }
            initial['name'] = f'{active_theme.name} draft'

    form = ThemeSettingsForm(
        request.POST or None,
        instance=instance,
        initial=initial,
    )
    if request.method == 'POST' and form.is_valid():
        theme = form.save(commit=False)
        theme.active = False
        theme.save()
        _record_activity(request, 'saved draft', theme, theme.name)
        messages.success(request, 'Theme draft saved. Public visitors still see the active theme.')
        return redirect('theme_manager')
    return render(request, 'dashboard/theme/form.html', {
        'form': form,
        'theme': instance,
        'color_fields': COLOR_FIELDS,
    })


@login_required
def theme_delete(request, pk):
    _require_theme_admin(request)
    theme = get_object_or_404(ThemeSettings, pk=pk, active=False)
    if request.method == 'POST':
        with transaction.atomic():
            _record_activity(request, 'deleted', theme, theme.name)
            theme.delete()
        if request.session.get('theme_preview_id') == pk:
            request.session.pop('theme_preview_id', None)
        messages.success(request, 'Theme draft deleted.')
        return redirect('theme_manager')
    return render(request, 'dashboard/theme/delete.html', {'theme': theme})


@login_required
@require_POST
def theme_publish(request, pk):
    _require_theme_admin(request)
    theme = get_object_or_404(ThemeSettings, pk=pk, active=False)
    with transaction.atomic():
        list(ThemeSettings.objects.select_for_update().values_list('pk', flat=True))
        ThemeSettings.objects.exclude(pk=theme.pk).update(active=False)
        theme.active = True
        theme.save(update_fields=['active'])
    request.session.pop('theme_preview_id', None)
    _record_activity(request, 'published', theme, theme.name)
    messages.success(request, 'Theme published on the public website.')
    return redirect('theme_manager')


@login_required
@require_POST
def theme_preview(request, pk):
    _require_theme_admin(request)
    theme = get_object_or_404(ThemeSettings, pk=pk, active=False)
    request.session['theme_preview_id'] = theme.pk
    return redirect('home')


@login_required
@require_POST
def theme_preview_exit(request):
    _require_theme_admin(request)
    request.session.pop('theme_preview_id', None)
    return redirect('home')


@login_required
@require_POST
def theme_reset(request):
    _require_theme_admin(request)
    with transaction.atomic():
        list(ThemeSettings.objects.select_for_update().values_list('pk', flat=True))
        ThemeSettings.objects.update(active=False)
        theme = ThemeSettings(name='WhiteRay default', active=True)
        theme.full_clean()
        theme.save()
    request.session.pop('theme_preview_id', None)
    _record_activity(request, 'reset', theme, 'Restored theme model defaults.')
    messages.success(request, 'A new default theme is active. Saved drafts were retained.')
    return redirect('theme_manager')
