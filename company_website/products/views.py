from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from company_website.home.views import global_context
from .models import Product


def product_list(request):
    ctx = global_context(request)
    qs = Product.objects.filter(status='published').prefetch_related('images')
    ctx['products'] = Paginator(qs.prefetch_related('images'), 12).get_page(request.GET.get('page'))
    return render(request, 'public/product_list.html', ctx)


def product_detail(request, slug):
    ctx = global_context(request)
    ctx['product'] = get_object_or_404(Product, slug=slug, status='published')
    return render(request, 'public/product_detail.html', ctx)
