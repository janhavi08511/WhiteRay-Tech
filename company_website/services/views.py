from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from company_website.about.models import AboutSection
from company_website.home.views import global_context
from .models import Service


def service_list(request):
    ctx = global_context(request)
    qs = Service.objects.filter(status='published')
    ctx['services'] = Paginator(qs, 12).get_page(request.GET.get('page'))
    ctx['process_steps'] = AboutSection.objects.filter(active=True, section_type='process')[:5]
    return render(request, 'public/service_list.html', ctx)


def service_detail(request, slug):
    ctx = global_context(request)
    service = get_object_or_404(Service, slug=slug, status='published')
    benefits = service.benefits
    if isinstance(benefits, dict) and isinstance(benefits.get('benefits'), list):
        benefits = benefits['benefits']
    ctx['service'] = service
    ctx['service_benefits'] = benefits if isinstance(benefits, list) else []
    return render(request, 'public/service_detail.html', ctx)
