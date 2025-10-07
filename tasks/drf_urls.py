from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token
from .drf_views import TaskListViewSet, TaskViewSet, UserViewSet, TelegramAuthViewSet, NotificationViewSet, TaskTrackingViewSet

# Создаем роутер для автоматической генерации URL
router = DefaultRouter()
router.register(r'task-lists', TaskListViewSet)
router.register(r'tasks', TaskViewSet)
router.register(r'users', UserViewSet)
router.register(r'telegram-auth', TelegramAuthViewSet, basename='telegram-auth')
router.register(r'notifications', NotificationViewSet, basename='notifications')
router.register(r'task-tracking', TaskTrackingViewSet, basename='task-tracking')

urlpatterns = [
    # DRF API routes
    path('v1/', include(router.urls)),
    path('v1/auth/token/', obtain_auth_token, name='api_token_auth'),
    
    # Legacy API routes (для обратной совместимости)
    path('task-lists/', include('tasks.urls')),
]
