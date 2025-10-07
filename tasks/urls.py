from django.urls import path
from . import api_views

urlpatterns = [
    # API для списков задач
    path('api/task-lists/', api_views.api_task_lists, name='api_task_lists'),
    path('api/task-lists/create/', api_views.api_create_task_list, name='api_create_task_list'),
    
    # API для задач
    path('api/task-lists/<int:task_list_id>/tasks/', api_views.api_tasks, name='api_tasks'),
    path('api/task-lists/<int:task_list_id>/tasks/create/', api_views.api_create_task, name='api_create_task'),
    path('api/tasks/<int:task_id>/', api_views.api_update_task, name='api_update_task'),
    path('api/tasks/<int:task_id>/delete/', api_views.api_delete_task, name='api_delete_task'),
    
    # API для пользователей
    path('api/users/', api_views.api_users, name='api_users'),
]
