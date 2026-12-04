from django.urls import path

from . import views

app_name = 'books'

urlpatterns = [
    path('', views.index, name='index'),
    path('<slug:slug>/', views.detail, name='detail'),
    path('<slug:slug>/read/', views.read, name='read'),
    path('<slug:slug>/file/', views.file, name='file'),
    path('<slug:slug>/download/', views.download, name='download'),
    path('<slug:slug>/volume/<int:n>/read/', views.read, name='volume_read'),
    path('<slug:slug>/volume/<int:n>/file/', views.file, name='volume_file'),
    path('<slug:slug>/volume/<int:n>/download/', views.download, name='volume_download'),
]
