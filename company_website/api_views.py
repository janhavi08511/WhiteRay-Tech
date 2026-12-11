import json
from django.conf import settings
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect
from .page_builder.models import Page
from .services.models import Service
from .products.models import Product
from .team.models import TeamMember
from .content.models import Article
from .navigation.models import NavigationItem


def api_index(request):
    return JsonResponse({'name': 'WhiteRay CMS API', 'version': 'v1', 'resources': [
        'pages', 'services', 'products', 'team', 'content', 'navigation',
    ]})


def paginate(request, queryset, serializer):
    paginator = Paginator(queryset, 20)
    page = paginator.get_page(request.GET.get('page'))
    return JsonResponse({
        'count': paginator.count,
        'next': page.next_page_number() if page.has_next() else None,
        'previous': page.previous_page_number() if page.has_previous() else None,
        'results': [serializer(obj) for obj in page.object_list],
    })


def page_json(page):
    return {'id': page.pk, 'title': page.title, 'slug': page.slug, 'url': page.url_path,
            'status': page.status, 'seo_title': page.seo_title, 'seo_description': page.seo_description}


@require_http_methods(['GET', 'POST'])
@csrf_protect
def pages_api(request):
    if request.method == 'POST':
        if not (
            request.user.is_authenticated
            and request.user.is_active
            and bool(settings.CMS_ADMIN_PASSWORD)
            and request.user.is_superuser
            and request.user.username == settings.CMS_ADMIN_USERNAME
        ):
            return JsonResponse({'detail': 'Authentication required.'}, status=401)
        try:
            data = json.loads(request.body or '{}')
        except json.JSONDecodeError:
            return JsonResponse({'detail': 'Invalid JSON.'}, status=400)
        required = ('title', 'slug', 'url_path')
        missing = [field for field in required if not data.get(field)]
        if missing:
            return JsonResponse({'detail': 'Missing fields.', 'fields': missing}, status=400)
        if Page.objects.filter(slug=data['slug']).exists() or Page.objects.filter(url_path=data['url_path']).exists():
            return JsonResponse({'detail': 'Slug or URL already exists.'}, status=409)
        status = data.get('status', 'draft')
        page = Page.objects.create(
            title=data['title'], slug=data['slug'], url_path=data['url_path'],
            description=data.get('description', ''), status=status,
            seo_title=data.get('seo_title', ''), seo_description=data.get('seo_description', ''),
            author=request.user,
        )
        return JsonResponse(page_json(page), status=201)
    search = request.GET.get('q', '').strip()
    queryset = Page.objects.filter(status='published')
    if search:
        queryset = queryset.filter(title__icontains=search)
    return paginate(request, queryset, page_json)


@require_http_methods(['GET'])
def services_api(request):
    qs = Service.objects.filter(status='published')
    return paginate(request, qs, lambda x: {'id': x.pk, 'title': x.title, 'slug': x.slug,
                                            'description': x.short_description, 'url': f'/services/{x.slug}/'})


@require_http_methods(['GET'])
def products_api(request):
    qs = Product.objects.filter(status='published')
    return paginate(request, qs, lambda x: {'id': x.pk, 'name': x.name, 'slug': x.slug,
                                            'description': x.short_description, 'url': f'/products/{x.slug}/'})


@require_http_methods(['GET'])
def team_api(request):
    qs = TeamMember.objects.filter(active=True)
    return paginate(request, qs, lambda x: {'id': x.pk, 'name': x.name, 'designation': x.designation,
                                            'department': x.department})


@require_http_methods(['GET'])
def content_api(request):
    qs = Article.objects.filter(status='published', published_at__lte=timezone.now())
    return paginate(request, qs, lambda x: {'id': x.pk, 'title': x.title, 'slug': x.slug,
                                            'excerpt': x.excerpt, 'url': f'/content/{x.slug}/'})


@require_http_methods(['GET'])
def navigation_api(request):
    qs = NavigationItem.objects.filter(active=True, parent=None).prefetch_related('children')
    return paginate(request, qs, lambda x: {
        'id': x.pk, 'label': x.label, 'url': x.url, 'new_window': x.new_window,
        'children': [{'id': c.pk, 'label': c.label, 'url': c.url} for c in x.children.filter(active=True)],
    })
