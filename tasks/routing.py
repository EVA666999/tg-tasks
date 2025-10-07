"""
WebSocket URL маршруты для задач.
"""

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # Общие обновления задач
    re_path(r'ws/tasks/$', consumers.TaskConsumer.as_asgi()),
    
    # Уведомления пользователя
    re_path(r'ws/notifications/$', consumers.NotificationConsumer.as_asgi()),
]
