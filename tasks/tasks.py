from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def check_overdue_tasks(self):
    """
    Проверяет просроченные задачи и создает уведомления.
    Только для задач, которые стали просроченными недавно (за последние 24 часа).
    """
    try:
        from tasks.models import Task, TaskTracking
        from notifications.models import Notification
        from notifications.notification_service import NotificationService
        from datetime import timedelta
        
        now = timezone.now()
        # Ищем задачи, которые стали просроченными за последние 24 часа
        recent_cutoff = now - timedelta(hours=24)
        
        overdue_tasks = Task.objects.filter(
            due_date__lt=now,
            due_date__gte=recent_cutoff,  # Только недавно просроченные
            status__in=['pending', 'in_progress']
        ).select_related('assigned_to', 'created_by', 'task_list')
        
        notifications_created = 0
        
        for task in overdue_tasks:
            # Проверяем, не было ли уже уведомлений о просрочке этой задачи за последние 24 часа
            from notifications.models import Notification
            recent_notifications = Notification.objects.filter(
                task_id=task.id,
                notification_type='task_overdue',
                created_at__gte=recent_cutoff
            ).exists()
            
            if recent_notifications:
                logger.info(f"Пропускаем задачу {task.id} - уведомление о просрочке уже отправлено")
                continue
            
            # Создаем уведомление для исполнителя
            if task.assigned_to:
                NotificationService.send_task_overdue_notification(task, task.assigned_to)
                notifications_created += 1
            
            # Создаем уведомление для создателя (если он не исполнитель)
            if task.created_by and task.created_by != task.assigned_to:
                NotificationService.send_task_overdue_notification(task, task.created_by)
                notifications_created += 1
            
            # Создаем уведомления для отслеживающих пользователей
            trackings = TaskTracking.objects.filter(
                task=task,
                is_active=True,
                tracking_type__in=['all', 'status_changes']
            ).select_related('user')
            
            for tracking in trackings:
                if tracking.user not in [task.assigned_to, task.created_by]:
                    NotificationService.send_task_overdue_notification(task, tracking.user)
                    notifications_created += 1
        
        logger.info(f"Checked {overdue_tasks.count()} recently overdue tasks, created {notifications_created} notifications")
        return f"Checked {overdue_tasks.count()} recently overdue tasks, created {notifications_created} notifications"
        
    except Exception as exc:
        logger.error(f"Error checking overdue tasks: {exc}")
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def cleanup_old_notifications(self, days=30):
    """
    Очистка старых уведомлений.
    
    Args:
        days: Количество дней для хранения уведомлений
    """
    try:
        from notifications.models import Notification
        
        cutoff_date = timezone.now() - timedelta(days=days)
        deleted_count = Notification.objects.filter(
            created_at__lt=cutoff_date
        ).delete()[0]
        
        logger.info(f"Cleaned up {deleted_count} old notifications")
        return f"Cleaned up {deleted_count} old notifications"
        
    except Exception as exc:
        logger.error(f"Error cleaning up old notifications: {exc}")
        raise self.retry(exc=exc, countdown=60)
