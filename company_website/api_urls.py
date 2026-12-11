from django.urls import path
from . import api_views

urlpatterns = [
    path('', api_views.api_index, name='api_index'),
    path('pages/', api_views.pages_api, name='api_pages'),
    path('services/', api_views.services_api, name='api_services'),
    path('products/', api_views.products_api, name='api_products'),
    path('team/', api_views.team_api, name='api_team'),
    path('content/', api_views.content_api, name='api_content'),
    path('navigation/', api_views.navigation_api, name='api_navigation'),
]
