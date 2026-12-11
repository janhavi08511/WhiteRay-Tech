from django.shortcuts import render

from company_website.home.views import global_context
from .models import TeamMember


def team_page(request):
    context = global_context(request)
    context['team'] = TeamMember.objects.filter(active=True).order_by('order', 'name')
    return render(request, 'public/team.html', context)
