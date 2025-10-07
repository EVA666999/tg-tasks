from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth import get_user_model
from notifications.models import Notification
from telegram_app.models import TelegramUser
import logging

logger = logging.getLogger(__name__)
User = get_user_model()


@shared_task(bind=True, max_retries=3)
def send_telegram_notification(self, notification_id, user_id, title, message, task_id, task_title):
    """
    Отправить уведомление в Telegram.
    """
    try:
        # Получаем пользователя
        user = User.objects.get(id=user_id)
        
        # Проверяем, есть ли у пользователя Telegram аккаунт
        try:
            telegram_user = TelegramUser.objects.get(user=user)
        except TelegramUser.DoesNotExist:
            logger.warning(f"У пользователя {user.username} нет Telegram аккаунта")
            return False
        
        # Отправляем реальное сообщение в Telegram
        try:
            from telegram_app.telegram_service import send_telegram_message
            import time
            
            # Для уведомлений в реальном времени задержка НЕ нужна
            # Отправляем сразу
            
            # Формируем красивое сообщение в зависимости от типа уведомления
            if "назначена" in title.lower() or "assigned" in title.lower():
                # Уведомление о назначении задачи
                message_text = f"🎯 <b>📋 Новая задача назначена</b>\n\n"
                message_text += f"<b>Задача:</b> {task_title or 'Без названия'}\n"
                message_text += f"<b>Описание:</b> {message}\n"
                if task_id:
                    from tasks.models import Task
                    try:
                        task = Task.objects.get(id=task_id)
                        if task.due_date:
                            message_text += f"<b>Срок выполнения:</b> {task.due_date.strftime('%d.%m.%Y %H:%M')}\n"
                    except Task.DoesNotExist:
                        pass
                message_text += f"\n<b>Время уведомления:</b> {timezone.now().strftime('%d.%m.%Y %H:%M')}"
                
            elif "просрочена" in title.lower() or "overdue" in title.lower():
                # Уведомление о просроченной задаче
                message_text = f"🚨 <b>⚠️ Задача просрочена</b>\n\n"
                message_text += f"<b>Задача:</b> {task_title or 'Без названия'}\n"
                message_text += f"<b>Описание:</b> {message}\n"
                if task_id:
                    from tasks.models import Task
                    try:
                        task = Task.objects.get(id=task_id)
                        if task.due_date:
                            message_text += f"<b>Срок выполнения:</b> {task.due_date.strftime('%d.%m.%Y %H:%M')}\n"
                    except Task.DoesNotExist:
                        pass
                message_text += f"\n<b>Время уведомления:</b> {timezone.now().strftime('%d.%m.%Y %H:%M')}"
                
            else:
                # Обычное уведомление
                message_text = f"🔔 <b>{title}</b>\n\n{message}"
                if task_title:
                    message_text += f"\n\n📋 <b>Задача:</b> {task_title}"
            
            # Отправляем сообщение
            success = send_telegram_message(telegram_user.telegram_id, message_text)
            
            if success:
                logger.info(f"✅ Telegram уведомление отправлено пользователю {user.username}: {title}")
                
                # Обновляем статус уведомления
                try:
                    notification = Notification.objects.get(id=notification_id)
                    notification.sent_via_telegram = True
                    notification.save(update_fields=['sent_via_telegram'])
                except Notification.DoesNotExist:
                    logger.error(f"Уведомление с ID {notification_id} не найдено")
                
                return True
            else:
                logger.error(f"❌ Не удалось отправить Telegram уведомление пользователю {user.username}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Ошибка отправки Telegram уведомления: {e}")
            return False
        
    except User.DoesNotExist:
        logger.error(f"Пользователь с ID {user_id} не найден")
        return False
    except Exception as exc:
        logger.error(f"Ошибка отправки Telegram уведомления: {exc}")
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def send_daily_summary(self):
    """
    Отправляет ежедневную сводку задач пользователям.
    Выполняется каждый день в полночь.
    """
    try:
        from users.models import User
        from tasks.models import Task, TaskTracking
        from notifications.models import Notification
        from notifications.notification_service import NotificationService
        
        today = timezone.now().date()
        users_with_activity = User.objects.filter(
            tasktracking__is_active=True
        ).distinct()
        
        summaries_sent = 0
        
        for user in users_with_activity:
            # Получаем задачи пользователя
            user_tasks = Task.objects.filter(
                assigned_to=user,
                status__in=['pending', 'in_progress']
            )
            
            # Получаем отслеживаемые задачи
            tracked_tasks = Task.objects.filter(
                tasktracking__user=user,
                tasktracking__is_active=True
            ).distinct()
            
            if user_tasks.exists() or tracked_tasks.exists():
                NotificationService.create_daily_summary_notification(
                    user, user_tasks, tracked_tasks, today
                )
                summaries_sent += 1
        
        logger.info(f"Sent {summaries_sent} daily summaries")
        return f"Sent {summaries_sent} daily summaries"
        
    except Exception as exc:
        logger.error(f"Error sending daily summary: {exc}")
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def send_weekly_report(self):
    """
    Отправляет еженедельный отчет о задачах.
    Выполняется каждое воскресенье.
    """
    try:
        from users.models import User
        from tasks.models import Task
        
        week_start = timezone.now().date() - timedelta(days=7)
        users_with_activity = User.objects.filter(
            tasktracking__is_active=True
        ).distinct()
        
        reports_sent = 0
        
        for user in users_with_activity:
            # Статистика за неделю
            completed_tasks = Task.objects.filter(
                assigned_to=user,
                status='completed',
                updated_at__date__gte=week_start
            ).count()
            
            pending_tasks = Task.objects.filter(
                assigned_to=user,
                status__in=['pending', 'in_progress']
            ).count()
            
            if completed_tasks > 0 or pending_tasks > 0:
                from notifications.notification_service import NotificationService
                NotificationService.create_weekly_report_notification(
                    user, completed_tasks, pending_tasks, week_start
                )
                reports_sent += 1
        
        logger.info(f"Sent {reports_sent} weekly reports")
        return f"Sent {reports_sent} weekly reports"
        
    except Exception as exc:
        logger.error(f"Error sending weekly report: {exc}")
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def cleanup_read_notifications(self, days=7):
    """
    Очистка прочитанных уведомлений старше указанного количества дней.
    
    Args:
        days: Количество дней для хранения прочитанных уведомлений
    """
    try:
        from notifications.models import Notification
        
        cutoff_date = timezone.now() - timedelta(days=days)
        deleted_count = Notification.objects.filter(
            is_read=True,
            created_at__lt=cutoff_date
        ).delete()[0]
        
        logger.info(f"Cleaned up {deleted_count} read notifications")
        return f"Cleaned up {deleted_count} read notifications"
        
    except Exception as exc:
        logger.error(f"Error cleaning up read notifications: {exc}")
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def send_grouped_overdue_notifications(self, user_id):
    """
    Отправить группированные уведомления о просроченных задачах.
    """
    try:
        from telegram_app.models import TelegramUser
        from tasks.models import Task
        from telegram_app.telegram_service import send_telegram_message
        
        user = User.objects.get(id=user_id)
        
        # Проверяем, есть ли у пользователя Telegram аккаунт
        try:
            telegram_user = TelegramUser.objects.get(user=user)
        except TelegramUser.DoesNotExist:
            logger.warning(f"У пользователя {user.username} нет Telegram аккаунта")
            return False
        
        # Получаем просроченные задачи пользователя
        now = timezone.now()
        overdue_tasks = Task.objects.filter(
            assigned_to=user,
            due_date__lt=now,
            status__in=['pending', 'in_progress']
        ).order_by('due_date')[:10]  # Максимум 10 задач
        
        if not overdue_tasks.exists():
            return True
        
        # Добавляем задержку для группированных уведомлений
        import random
        delay = random.uniform(2.0, 5.0)
        time.sleep(delay)
        
        # Формируем группированное сообщение
        message_text = f"🚨 <b>Просроченные задачи ({overdue_tasks.count()})</b>\n\n"
        
        for i, task in enumerate(overdue_tasks, 1):
            priority_emoji = {
                'low': '🟢',
                'medium': '🟡', 
                'high': '🔴'
            }.get(task.priority, '⚪')
            
            message_text += f"{i}. {priority_emoji} <b>{task.title}</b>\n"
            message_text += f"   📁 {task.task_list.name}\n"
            message_text += f"   📅 Просрочена: {task.due_date.strftime('%d.%m.%Y %H:%M')}\n\n"
        
        if overdue_tasks.count() > 10:
            message_text += f"... и еще {overdue_tasks.count() - 10} задач\n\n"
        
        message_text += "🌐 <a href='http://127.0.0.1:8000/dashboard/'>Открыть веб-приложение</a>"
        
        # Отправляем группированное сообщение
        success = send_telegram_message(telegram_user.telegram_id, message_text)
        
        if success:
            logger.info(f"✅ Группированное уведомление о {overdue_tasks.count()} просроченных задачах отправлено пользователю {user.username}")
            return True
        else:
            logger.error(f"❌ Не удалось отправить группированное уведомление пользователю {user.username}")
            return False
            
    except User.DoesNotExist:
        logger.error(f"Пользователь с ID {user_id} не найден")
        return False
    except Exception as exc:
        logger.error(f"Ошибка отправки группированного уведомления: {exc}")
        raise self.retry(exc=exc, countdown=60)
