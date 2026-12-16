from django.urls import path

from apps.finance import views as fin

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('login/', views.DashLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('api/live/', views.live_api, name='live_api'),

    path('visitors/', views.visitors, name='visitors'),
    path('visitors/export.csv', views.visitors_export, name='visitors_export'),
    path('visitors/<int:pk>/', views.visitor_detail, name='visitor_detail'),

    path('orders/', views.book_orders, name='book_orders'),
    path('orders/<int:pk>/<str:action>/', views.book_order_action, name='book_order_action'),

    path('downloads/', views.book_downloads, name='book_downloads'),
    path('downloads/export.csv', views.book_downloads_export, name='book_downloads_export'),
    path('downloads/<int:pk>/', views.book_download_detail, name='book_download_detail'),

    path('messages/', views.messages_list, name='messages'),
    path('messages/read-all/', views.messages_mark_all, name='messages_mark_all'),
    path('messages/<int:pk>/', views.message_detail, name='message_detail'),
    path('messages/<int:pk>/<str:action>/', views.message_action, name='message_action'),

    path('finance/', fin.finance_home, name='finance'),
    path('finance/report.pdf', fin.finance_report_pdf, name='finance_report_pdf'),
    path('finance/<str:kind>/new/', fin.finance_edit, name='finance_new'),
    path('finance/<str:kind>/<int:pk>/', fin.finance_edit, name='finance_edit'),
    path('finance/<str:kind>/<int:pk>/delete/', fin.finance_delete, name='finance_delete'),

    path('subscribers/', views.subscribers, name='subscribers'),

    path('about-text/', views.singleton_edit, {'key': 'profile'}, name='profile'),
    path('site-settings/', views.singleton_edit, {'key': 'settings'}, name='settings'),
    path('account/', views.PasswordView.as_view(), name='account'),

    path('content/<str:key>/', views.resource_list, name='resource_list'),
    path('content/book-reviews/<int:pk>/reply/', views.book_review_reply, name='book_review_reply'),
    path('content/<str:key>/new/', views.resource_edit, name='resource_new'),
    path('content/<str:key>/reorder/', views.resource_reorder, name='resource_reorder'),
    path('content/<str:key>/<int:pk>/', views.resource_edit, name='resource_edit'),
    path('content/<str:key>/<int:pk>/delete/', views.resource_delete, name='resource_delete'),
    path('content/<str:key>/<int:pk>/toggle/<str:field>/', views.resource_toggle, name='resource_toggle'),
]
