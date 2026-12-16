from django.urls import path

from . import views

app_name = 'booking'

urlpatterns = [
    path('', views.book, name='book'),
    path('slots/', views.slots_json, name='slots'),
    path('done/<str:token>/', views.done, name='done'),
    path('done/<str:token>/call.ics', views.ics, name='ics'),
]
