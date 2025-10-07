from django.core.management.base import BaseCommand
from django.utils import timezone
from notifications.notification_service import notification_service
from tasks.models import Task
import logging
import sys
import os

# Устанавливаем кодировку UTF-8 для вывода
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.detach())
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.detach())

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Команда для проверки просроченных задач и отправки уведомлений.
    
    Использование:
    python manage.py check_overdue_tasks
    """
    
    help = 'Проверяет просроченные задачи и отправляет уведомления в Telegram'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Показать какие задачи будут проверены без отправки уведомлений',
        )
        parser.add_argument(
            '--hours-ahead',
            type=int,
            default=24,
            help='За сколько часов до срока уведомлять о приближающихся задачах (по умолчанию: 24)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        hours_ahead = options['hours_ahead']
        
        self.stdout.write(
            self.style.SUCCESS('🔍 Начинаем проверку просроченных задач...')
        )
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING('⚠️  Режим тестирования - уведомления не будут отправлены')
            )
        
        # Проверяем просроченные задачи
        self.check_overdue_tasks(dry_run)
        
        # Проверяем задачи с приближающимся сроком
        self.check_tasks_due_soon(hours_ahead, dry_run)
        
        self.stdout.write(
            self.style.SUCCESS('✅ Проверка завершена!')
        )

    def check_overdue_tasks(self, dry_run=False):
        """Проверка просроченных задач."""
        self.stdout.write('\n📅 Проверяем просроченные задачи...')
        
        now = timezone.now()
        
        # Найти просроченные задачи
        overdue_tasks = Task.objects.filter(
            due_date__lt=now,
            status__in=['pending', 'in_progress'],
            assigned_to__isnull=False
        ).select_related('assigned_to', 'task_list')
        
        if not overdue_tasks.exists():
            self.stdout.write('✅ Просроченных задач не найдено')
            return
        
        self.stdout.write(f'🚨 Найдено просроченных задач: {overdue_tasks.count()}')
        
        for task in overdue_tasks:
            # Проверить, не было ли уже уведомления о просрочке
            from notifications.models import Notification
            
            existing_notification = Notification.objects.filter(
                task_id=task.id,
                notification_type='task_overdue',
                created_at__gte=task.due_date
            ).exists()
            
            if existing_notification:
                self.stdout.write(
                    f'   ⏭️  Пропускаем: {task.title} (уведомление уже отправлено)'
                )
                continue
            
            if dry_run:
                self.stdout.write(
                    f'   📤 Будет отправлено уведомление: {task.title} → {task.assigned_to.username}'
                )
            else:
                try:
                    notification_service.notify_task_overdue(task)
                    self.stdout.write(
                        f'   ✅ Уведомление отправлено: {task.title} → {task.assigned_to.username}'
                    )
                except Exception as e:
                    self.stdout.write(
                        f'   ❌ Ошибка отправки: {task.title} - {str(e)}'
                    )

    def check_tasks_due_soon(self, hours_ahead, dry_run=False):
        """Проверка задач с приближающимся сроком."""
        self.stdout.write(f'\n⏰ Проверяем задачи с приближающимся сроком ({hours_ahead} часов)...')
        
        now = timezone.now()
        from datetime import timedelta
        
        due_soon_time = now + timedelta(hours=hours_ahead)
        
        # Найти задачи с приближающимся сроком
        due_soon_tasks = Task.objects.filter(
            due_date__gte=now,
            due_date__lte=due_soon_time,
            status__in=['pending', 'in_progress'],
            assigned_to__isnull=False
        ).select_related('assigned_to', 'task_list')
        
        if not due_soon_tasks.exists():
            self.stdout.write('✅ Задач с приближающимся сроком не найдено')
            return
        
        self.stdout.write(f'⏳ Найдено задач с приближающимся сроком: {due_soon_tasks.count()}')
        
        for task in due_soon_tasks:
            # Проверить, не было ли уже уведомления
            from notifications.models import Notification
            
            existing_notification = Notification.objects.filter(
                task_id=task.id,
                notification_type='task_due_soon',
                created_at__gte=now - timedelta(hours=hours_ahead)
            ).exists()
            
            if existing_notification:
                self.stdout.write(
                    f'   ⏭️  Пропускаем: {task.title} (уведомление уже отправлено)'
                )
                continue
            
            if dry_run:
                self.stdout.write(
                    f'   📤 Будет отправлено уведомление: {task.title} → {task.assigned_to.username}'
                )
            else:
                try:
                    notification_service.notify_task_due_soon(task)
                    self.stdout.write(
                        f'   ✅ Уведомление отправлено: {task.title} → {task.assigned_to.username}'
                    )
                except Exception as e:
                    self.stdout.write(
                        f'   ❌ Ошибка отправки: {task.title} - {str(e)}'
                    )