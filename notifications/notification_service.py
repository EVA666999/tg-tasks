"""
Сервис для отправки уведомлений пользователям.
"""
from django.contrib.auth import get_user_model
from notifications.models import Notification
from notifications.online_service import OnlineUserService
from tasks.websocket_service import WebSocketService
from notifications.tasks import send_telegram_notification
from typing import Optional
import logging

logger = logging.getLogger(__name__)
User = get_user_model()


class NotificationService:
    """Сервис для управления уведомлениями."""
    
    @staticmethod
    def send_notification(
        user_id: int,
        task_id: int,
        task_title: str,
        notification_type: str,
        title: str,
        message: str
    ) -> Optional[Notification]:
        """
        Отправить уведомление пользователю.
        
        Приоритет:
        1. Если пользователь онлайн - отправляем через WebSocket И Telegram
        2. Если пользователь офлайн - отправляем только в Telegram
        """
        try:
            user = User.objects.get(id=user_id)
            logger.info(f"Создание уведомления для пользователя {user.username} (ID: {user_id})")
            
            # Создаем уведомление в базе данных
            notification = Notification.objects.create(
                user=user,
                task_id=task_id,
                task_title=task_title,
                notification_type=notification_type,
                title=title,
                message=message
            )
            logger.info(f"Уведомление создано в БД с ID {notification.id}")
            
            # Проверяем, онлайн ли пользователь
            is_online = OnlineUserService.is_user_online(user_id)
            logger.info(f"Пользователь {user.username} {'онлайн' if is_online else 'офлайн'}")
            
            # Отправляем уведомления в реальном времени
            if is_online:
                # Пользователь онлайн - отправляем через WebSocket И Telegram
                NotificationService._send_websocket_notification(notification)
                NotificationService._send_telegram_notification(notification)
                logger.info(f"Уведомление отправлено через WebSocket И Telegram пользователю {user.username}")
            else:
                # Пользователь офлайн - отправляем только в Telegram
                NotificationService._send_telegram_notification(notification)
                logger.info(f"Уведомление отправлено в Telegram пользователю {user.username}")
            
            # Дополнительно: для критических уведомлений отправляем немедленно
            if notification_type in ['task_assigned', 'task_overdue']:
                NotificationService._send_immediate_telegram_notification(notification)
            
            return notification
            
        except User.DoesNotExist:
            logger.error(f"Пользователь с ID {user_id} не найден")
            return None
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления: {e}")
            return None
    
    @staticmethod
    def _send_websocket_notification(notification: Notification):
        """Отправить уведомление через WebSocket."""
        try:
            # Отправляем через WebSocket
            WebSocketService.send_notification_created(notification)
            
            # Отмечаем как отправленное через WebSocket
            notification.sent_via_websocket = True
            notification.save(update_fields=['sent_via_websocket'])
            
        except Exception as e:
            logger.error(f"Ошибка отправки WebSocket уведомления: {e}")
    
    @staticmethod
    def _send_telegram_notification(notification: Notification):
        """Отправить уведомление в Telegram."""
        try:
            # Отправляем задачу в Celery для отправки в Telegram
            send_telegram_notification.delay(
                notification.id,
                notification.user.id,
                notification.title,
                notification.message,
                notification.task_id,
                notification.task_title
            )
            
            # Отмечаем как отправленное в Telegram
            notification.sent_via_telegram = True
            notification.save(update_fields=['sent_via_telegram'])
            
        except Exception as e:
            logger.error(f"Ошибка отправки Telegram уведомления: {e}")
    
    @staticmethod
    def send_task_assigned_notification(task, assigned_user):
        """Отправить уведомление о назначении задачи."""
        logger.info(f"Отправка уведомления о назначении задачи {task.id} пользователю {assigned_user.username}")
        return NotificationService.send_notification(
            user_id=assigned_user.id,
            task_id=task.id,
            task_title=task.title,
            notification_type='task_assigned',
            title='Новая задача назначена',
            message=f'Вам назначена новая задача: {task.title}'
        )
    
    @staticmethod
    def create_daily_summary_notification(user, user_tasks, tracked_tasks, date):
        """Создать уведомление с ежедневной сводкой."""
        return NotificationService.send_notification(
            user_id=user.id,
            task_id=0,
            task_title='',
            notification_type='daily_summary',
            title='Ежедневная сводка',
            message=f'У вас {user_tasks.count()} назначенных задач и {tracked_tasks.count()} отслеживаемых задач на {date}'
        )
    
    @staticmethod
    def create_weekly_report_notification(user, completed_tasks, pending_tasks, week_start):
        """Создать уведомление с еженедельным отчетом."""
        return NotificationService.send_notification(
            user_id=user.id,
            task_id=0,
            task_title='',
            notification_type='weekly_report',
            title='Еженедельный отчет',
            message=f'За неделю с {week_start}: завершено {completed_tasks} задач, в работе {pending_tasks} задач'
        )
    
    @staticmethod
    def get_user_notifications(user_id: int, limit: int = 50):
        """Получить уведомления пользователя."""
        return Notification.objects.filter(user_id=user_id).order_by('-created_at')[:limit]
    
    @staticmethod
    def mark_notification_as_read(notification_id: int):
        """Отметить уведомление как прочитанное."""
        try:
            notification = Notification.objects.get(id=notification_id)
            notification.is_read = True
            notification.save(update_fields=['is_read'])
            return True
        except Notification.DoesNotExist:
            return False
    
    @staticmethod
    def mark_all_notifications_read(user_id: int):
        """Отметить все уведомления пользователя как прочитанные."""
        updated_count = Notification.objects.filter(
            user_id=user_id,
            is_read=False
        ).update(is_read=True)
        return updated_count
    
    @staticmethod
    def send_task_overdue_notification(task, user):
        """Отправить уведомление о просроченной задаче."""
        # Создаем уведомление в БД для отслеживания
        notification = Notification.objects.create(
            user=user,
            title='Задача просрочена',
            message=f'Задача "{task.title}" просрочена',
            notification_type='task_overdue',
            task_id=task.id,
            task_title=task.title,
            is_read=False
        )
        
        # Отправляем только красивое форматированное уведомление в Telegram
        from notifications.tasks import send_telegram_notification
        send_telegram_notification.delay(
            notification.id,
            user.id,
            'Задача просрочена',
            f'Задача "{task.title}" просрочена',
            task.id,
            task.title
        )
        
        logger.info(f"Отправлено красивое уведомление о просрочке задачи {task.id} пользователю {user.username}")
        return notification
    
    @staticmethod
    def send_task_due_soon_notification(task, user):
        """Отправить уведомление о приближающемся сроке задачи."""
        return NotificationService.send_notification(
            user_id=user.id,
            task_id=task.id,
            task_title=task.title,
            notification_type='task_due_soon',
            title='Срок задачи приближается',
            message=f'Задача "{task.title}" должна быть выполнена в ближайшее время'
        )
    
    @staticmethod
    def _send_immediate_telegram_notification(notification: Notification):
        """Отправить уведомление в Telegram немедленно (синхронно)."""
        try:
            from telegram_app.models import TelegramUser
            from telegram_app.telegram_service import send_telegram_message
            
            # Проверяем, есть ли у пользователя Telegram аккаунт
            try:
                telegram_user = TelegramUser.objects.get(user=notification.user)
            except TelegramUser.DoesNotExist:
                logger.warning(f"У пользователя {notification.user.username} нет Telegram аккаунта")
                return False
            
            # Формируем сообщение
            if "назначена" in notification.title.lower() or "assigned" in notification.title.lower():
                message_text = f"🎯 <b>📋 Новая задача назначена</b>\n\n"
                message_text += f"<b>Задача:</b> {notification.task_title or 'Без названия'}\n"
                message_text += f"<b>Описание:</b> {notification.message}\n"
                if notification.task_id:
                    from tasks.models import Task
                    try:
                        task = Task.objects.get(id=notification.task_id)
                        if task.due_date:
                            message_text += f"<b>Срок выполнения:</b> {task.due_date.strftime('%d.%m.%Y %H:%M')}\n"
                    except Task.DoesNotExist:
                        pass
                message_text += f"\n<b>Время уведомления:</b> {notification.created_at.strftime('%d.%m.%Y %H:%M')}"
            else:
                message_text = f"🔔 <b>{notification.title}</b>\n\n{notification.message}"
                if notification.task_title:
                    message_text += f"\n\n📋 <b>Задача:</b> {notification.task_title}"
            
            # Отправляем сообщение немедленно
            success = send_telegram_message(telegram_user.telegram_id, message_text)
            
            if success:
                logger.info(f"✅ Немедленное Telegram уведомление отправлено пользователю {notification.user.username}: {notification.title}")
                return True
            else:
                logger.error(f"❌ Не удалось отправить немедленное Telegram уведомление пользователю {notification.user.username}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Ошибка отправки немедленного Telegram уведомления: {e}")
            return False