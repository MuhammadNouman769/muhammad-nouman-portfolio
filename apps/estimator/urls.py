from django.urls import path

from . import views

app_name = 'estimator'

urlpatterns = [
    path('', views.estimate, name='estimate'),
    path('calc/', views.estimate_json, name='calc'),
    path('done/<str:token>/', views.done, name='done'),
]
