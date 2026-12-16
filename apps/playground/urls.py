from django.urls import path

from . import views

app_name = 'playground'

api_patterns = [
    path('', views.index, name='api_index'),
    path('projects/', views.projects),
    path('projects/<slug:slug>/', views.project_detail),
    path('blog/', views.blog),
    path('books/', views.books),
    path('skills/', views.skills),
    path('services/', views.services),
    path('estimate/options/', views.estimate_options),
    path('estimate/', views.estimate),
    path('health/', views.health),
]

urlpatterns = [path('', views.playground, name='playground')]
