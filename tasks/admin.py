from django.contrib import admin
from .models import TaskList, Task, TaskTracking


@admin.register(TaskList)
class TaskListAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'created_at']
    list_filter = ['created_at', 'owner']
    search_fields = ['name', 'description']


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'task_list', 'assigned_to', 'status', 'priority', 'due_date', 'created_at']
    list_filter = ['status', 'priority', 'created_at', 'due_date', 'task_list']
    search_fields = ['title', 'description']
    raw_id_fields = ['assigned_to']


@admin.register(TaskTracking)
class TaskTrackingAdmin(admin.ModelAdmin):
    list_display = ['user', 'task', 'tracking_type', 'is_active', 'created_at', 'last_notified_at']
    list_filter = ['tracking_type', 'is_active', 'created_at']
    search_fields = ['user__username', 'task__title']
    raw_id_fields = ['user', 'task']
    
    def get_tracking_type_display_ru(self, obj):
        return obj.get_tracking_type_display_ru()
    get_tracking_type_display_ru.short_description = 'Тип отслеживания'
