import os
from celery import Celery

# Устанавливаем переменную окружения для Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'task_manager.settings')

# Создаем экземпляр Celery
app = Celery('task_manager')

# Используем строку конфигурации Django для настройки Celery
app.config_from_object('django.conf:settings', namespace='CELERY')

# Автоматически находим задачи в приложениях Django
app.autodiscover_tasks()

# Настройки для периодических задач
app.conf.beat_schedule = {
    'check-overdue-tasks': {
        'task': 'tasks.tasks.check_overdue_tasks',
        'schedule': 60.0,  # Каждую минуту
    },
    'send-daily-summary': {
        'task': 'notifications.tasks.send_daily_summary',
        'schedule': 86400.0,  # Каждый день в полночь
    },
    'send-weekly-report': {
        'task': 'notifications.tasks.send_weekly_report',
        'schedule': 604800.0,  # Каждую неделю
    },
    'cleanup-old-notifications': {
        'task': 'tasks.tasks.cleanup_old_notifications',
        'schedule': 86400.0,  # Каждый день
    },
    'cleanup-read-notifications': {
        'task': 'notifications.tasks.cleanup_read_notifications',
        'schedule': 86400.0,  # Каждый день
    },
    'cleanup-inactive-telegram-users': {
        'task': 'telegram_app.tasks.cleanup_inactive_telegram_users',
        'schedule': 86400.0,  # Каждый день
    },
}

# Настройки для результатов задач
app.conf.result_backend = 'django-db'
app.conf.result_expires = 3600  # Результаты хранятся 1 час

# Настройки для очередей
app.conf.task_routes = {
    'tasks.tasks.*': {'queue': 'tasks'},
    'notifications.tasks.*': {'queue': 'notifications'},
    'telegram_app.tasks.*': {'queue': 'telegram'},
}

# Настройки для retry
app.conf.task_acks_late = True
app.conf.task_reject_on_worker_lost = True
app.conf.task_default_retry_delay = 60  # 1 минута
app.conf.task_max_retries = 3

@app.task(bind=True)
def debug_task(self):
    """Отладочная задача для проверки работы Celery."""
    print(f'Request: {self.request!r}')
    return 'Celery is working!'
