from django.urls import path
from . import api_views, views

urlpatterns = [
    # Страница уведомлений
    path('', views.notifications_page, name='notifications'),
    
    # API для уведомлений
    path('api/notifications/', api_views.api_notifications, name='api_notifications'),
    path('api/notifications/<int:notification_id>/read/', api_views.api_mark_notification_read, name='api_mark_notification_read'),
    path('api/notifications/read-all/', api_views.api_mark_all_notifications_read, name='api_mark_all_notifications_read'),
    path('api/notifications/stats/', api_views.api_notification_stats, name='api_notification_stats'),
]
