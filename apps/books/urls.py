from django.urls import path

from . import views

app_name = 'books'

urlpatterns = [
    path('', views.index, name='index'),
    path('private/<path:name>', views.staff_file, name='staff_file'),
    path('order/<str:token>/', views.order_status, name='order'),
    path('<slug:slug>/buy/', views.buy, name='buy'),
    path('<slug:slug>/volume/<int:n>/page/<int:page>/', views.page_image, name='page'),
    path('<slug:slug>/', views.detail, name='detail'),
    path('<slug:slug>/read/', views.read, name='read'),
    path('<slug:slug>/download/', views.download, name='download'),
    path('<slug:slug>/volume/<int:n>/read/', views.read, name='volume_read'),
    path('<slug:slug>/volume/<int:n>/download/', views.download, name='volume_download'),
]
