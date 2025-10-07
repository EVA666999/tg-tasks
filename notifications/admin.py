from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'user', 'notification_type', 'is_read', 'sent_via_telegram', 'created_at']
    list_filter = ['notification_type', 'is_read', 'sent_via_telegram', 'created_at']
    search_fields = ['title', 'message', 'user__username', 'task_title']
    raw_id_fields = ['user']
    readonly_fields = ['created_at']
    
    def get_notification_type_display_ru(self, obj):
        return obj.get_notification_type_display_ru()
    get_notification_type_display_ru.short_description = 'Тип уведомления'
