"""
URL configuration for company_website project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.views.generic import TemplateView
from company_website.home.views import home, about_page, content_list, content_detail, robots, sitemap
from company_website.team.views import team_page
from company_website.services.views import service_list, service_detail
from company_website.products.views import product_list, product_detail
from company_website.dashboard import views as dashboard_views
from company_website.page_builder.views import preview_page, save_and_publish, public_page, save_section_draft

urlpatterns = [
    path('', home, name='home'),
    path('robots.txt', robots, name='robots'),
    path('sitemap.xml', sitemap, name='sitemap'),
    path('services/', service_list, name='service_list'),
    path('services/<slug:slug>/', service_detail, name='service_detail'),
    path('products/', product_list, name='product_list'),
    path('products/<slug:slug>/', product_detail, name='product_detail'),
    path('about/', about_page, name='about'),
    path('team/', team_page, name='team'),
    path('content/', content_list, name='content_list'),
    path('content/<slug:slug>/', content_detail, name='content_detail'),
    path('admin/', include('company_website.dashboard.urls')),
    path('admin/preview/<slug:slug>/', login_required(preview_page), name='preview_page'),
    path('admin/page-builder/<slug:slug>/publish/', login_required(save_and_publish), name='page_publish'),
    path('admin/page-builder/<int:pk>/draft/', login_required(save_section_draft), name='page_draft_save'),
    path('api/v1/', include('company_website.api_urls')),
    re_path(r'^(?P<url_path>.+)/$', public_page, name='dynamic_page'),
]

handler404 = 'company_website.home.views.page_not_found'

if settings.DEBUG and not settings.USE_CLOUDINARY_STORAGE:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
