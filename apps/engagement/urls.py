from django.urls import path

from . import views

app_name = 'engagement'

urlpatterns = [
    path('like/<str:target_type>/<int:pk>/', views.like, name='like'),
    path('comment/<str:target_type>/<int:pk>/', views.comment, name='comment'),
]
