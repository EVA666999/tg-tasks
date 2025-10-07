import os
import requests
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramService:
    """
    Сервис для отправки уведомлений через Telegram.
    """
    
    def __init__(self):
        self.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        self.chat_id = os.getenv('TELEGRAM_CHAT_ID')
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"
    
    def send_message(self, message: str, parse_mode: str = 'HTML') -> bool:
        """
        Отправить сообщение в Telegram.
        
        Args:
            message: Текст сообщения
            parse_mode: Режим парсинга (HTML, Markdown)
            
        Returns:
            bool: True если сообщение отправлено успешно
        """
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram credentials not configured")
            return False
        
        try:
            url = f"{self.api_url}/sendMessage"
            data = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': parse_mode
            }
            
            response = requests.post(url, data=data, timeout=10)
            response.raise_for_status()
            
            logger.info(f"Telegram message sent successfully: {message[:50]}...")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending Telegram message: {e}")
            return False
    
    def send_task_notification(self, task_title: str, task_description: str, 
                             notification_type: str, due_date: Optional[str] = None, 
                             user_telegram_id: Optional[str] = None) -> bool:
        """
        Отправить уведомление о задаче.
        
        Args:
            task_title: Название задачи
            task_description: Описание задачи
            notification_type: Тип уведомления
            due_date: Срок выполнения (опционально)
            user_telegram_id: Telegram ID пользователя (опционально)
            
        Returns:
            bool: True если уведомление отправлено успешно
        """
        if notification_type == 'task_assigned':
            title = "📋 Новая задача назначена"
            emoji = "🎯"
        elif notification_type == 'task_overdue':
            title = "⚠️ Задача просрочена"
            emoji = "🚨"
        elif notification_type == 'task_due_soon':
            title = "⏰ Задача скоро истекает"
            emoji = "⏳"
        elif notification_type == 'task_tracking_subscribed':
            title = "🔔 Подписка на отслеживание задачи"
            emoji = "👀"
        elif notification_type == 'task_tracking_unsubscribed':
            title = "🔕 Отписка от отслеживания задачи"
            emoji = "👋"
        else:
            title = "📢 Уведомление о задаче"
            emoji = "📝"
        
        message = f"{emoji} <b>{title}</b>\n\n"
        message += f"<b>Задача:</b> {task_title}\n"
        
        if task_description:
            message += f"<b>Описание:</b> {task_description}\n"
        
        if due_date:
            message += f"<b>Срок выполнения:</b> {due_date}\n"
        
        message += f"\n<i>Время уведомления:</i> {self._get_current_time()}"
        
        # Если указан Telegram ID пользователя, отправляем ему лично
        if user_telegram_id:
            return self.send_message_to_user(message, user_telegram_id)
        else:
            # Иначе отправляем в общий чат
            return self.send_message(message)
    
    def send_message_to_user(self, message: str, user_telegram_id: str, parse_mode: str = 'HTML') -> bool:
        """
        Отправить сообщение конкретному пользователю в Telegram.
        
        Args:
            message: Текст сообщения
            user_telegram_id: Telegram ID пользователя
            parse_mode: Режим парсинга (HTML, Markdown)
            
        Returns:
            bool: True если сообщение отправлено успешно
        """
        if not self.bot_token:
            logger.warning("Telegram bot token not configured")
            return False
        
        try:
            url = f"{self.api_url}/sendMessage"
            data = {
                'chat_id': user_telegram_id,
                'text': message,
                'parse_mode': parse_mode
            }
            
            response = requests.post(url, data=data, timeout=10)
            response.raise_for_status()
            
            logger.info(f"Telegram message sent to user {user_telegram_id}: {message[:50]}...")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send Telegram message to user {user_telegram_id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending Telegram message to user {user_telegram_id}: {e}")
            return False
    
    def _get_current_time(self) -> str:
        """Получить текущее время в московском часовом поясе."""
        from django.utils import timezone
        import pytz
        
        moscow_tz = pytz.timezone('Europe/Moscow')
        now = timezone.now().astimezone(moscow_tz)
        return now.strftime('%d.%m.%Y %H:%M')


# Глобальный экземпляр сервиса
telegram_service = TelegramService()
