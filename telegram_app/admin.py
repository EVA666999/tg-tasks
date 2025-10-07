from django.contrib import admin
from .models import TelegramUser


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ['user', 'telegram_id', 'telegram_username', 'first_name', 'last_name', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['user__username', 'telegram_id', 'telegram_username', 'first_name', 'last_name']
    raw_id_fields = ['user']
    readonly_fields = ['created_at']
