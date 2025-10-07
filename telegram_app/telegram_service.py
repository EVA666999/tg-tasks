"""
Сервис для отправки уведомлений в Telegram.
Использует прямые HTTP запросы к Telegram Bot API для совместимости с Celery.
"""

import os
import logging
import requests
from typing import Optional

logger = logging.getLogger(__name__)


def send_telegram_message(telegram_id: int, message: str, parse_mode: str = 'HTML') -> bool:
    """
    Отправить сообщение пользователю в Telegram через Bot API.
    
    Args:
        telegram_id: ID пользователя в Telegram
        message: Текст сообщения
        parse_mode: Режим парсинга (HTML, Markdown)
        
    Returns:
        bool: True если сообщение отправлено успешно, False в противном случае
    """
    try:
        bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not bot_token:
            logger.error("TELEGRAM_BOT_TOKEN not found in environment variables")
            return False
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        data = {
            'chat_id': telegram_id,
            'text': message,
            'parse_mode': parse_mode
        }
        
        response = requests.post(url, json=data, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ Сообщение отправлено пользователю {telegram_id}")
            return True
        else:
            logger.error(f"❌ Ошибка отправки сообщения: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Ошибка отправки Telegram сообщения: {e}")
        return False


def send_telegram_notification(telegram_id: int, title: str, message: str, 
                              task_title: Optional[str] = None, 
                              task_due_date: Optional[str] = None) -> bool:
    """
    Отправить уведомление в Telegram с красивым форматированием.
    
    Args:
        telegram_id: ID пользователя в Telegram
        title: Заголовок уведомления
        message: Текст уведомления
        task_title: Название задачи (опционально)
        task_due_date: Срок выполнения задачи (опционально)
        
    Returns:
        bool: True если сообщение отправлено успешно, False в противном случае
    """
    try:
        # Формируем красивое сообщение в зависимости от типа уведомления
        if "назначена" in title.lower() or "assigned" in title.lower():
            # Уведомление о назначении задачи
            message_text = f"🎯 <b>📋 Новая задача назначена</b>\n\n"
            message_text += f"<b>Задача:</b> {task_title or 'Без названия'}\n"
            message_text += f"<b>Описание:</b> {message}\n"
            if task_due_date:
                message_text += f"<b>Срок выполнения:</b> {task_due_date}\n"
            message_text += f"\n📱 <i>Проверьте детали в веб-приложении</i>"
            
        elif "просрочена" in title.lower() or "overdue" in title.lower():
            # Уведомление о просроченной задаче
            message_text = f"⚠️ <b>🚨 Задача просрочена!</b>\n\n"
            message_text += f"<b>Задача:</b> {task_title or 'Без названия'}\n"
            message_text += f"<b>Описание:</b> {message}\n"
            if task_due_date:
                message_text += f"<b>Была должна быть выполнена:</b> {task_due_date}\n"
            message_text += f"\n🔥 <i>Требует немедленного внимания!</i>"
            
        elif "изменена" in title.lower() or "updated" in title.lower():
            # Уведомление об изменении задачи
            message_text = f"📝 <b>✏️ Задача изменена</b>\n\n"
            message_text += f"<b>Задача:</b> {task_title or 'Без названия'}\n"
            message_text += f"<b>Изменения:</b> {message}\n"
            if task_due_date:
                message_text += f"<b>Срок выполнения:</b> {task_due_date}\n"
            message_text += f"\n📱 <i>Проверьте обновления в веб-приложении</i>"
            
        else:
            # Общее уведомление
            message_text = f"🔔 <b>{title}</b>\n\n"
            message_text += f"{message}\n"
            if task_title:
                message_text += f"\n<b>Задача:</b> {task_title}"
            if task_due_date:
                message_text += f"\n<b>Срок:</b> {task_due_date}"
        
        return send_telegram_message(telegram_id, message_text)
        
    except Exception as e:
        logger.error(f"❌ Ошибка формирования Telegram уведомления: {e}")
        return False
