from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def cleanup_inactive_telegram_users(self, days=30):
    """
    Очистка неактивных пользователей Telegram.
    
    Args:
        days: Количество дней неактивности
    """
    try:
        from django.utils import timezone
        from datetime import timedelta
        from telegram_app.models import TelegramUser
        
        cutoff_date = timezone.now() - timedelta(days=days)
        inactive_users = TelegramUser.objects.filter(
            last_activity__lt=cutoff_date,
            is_active=True
        )
        
        deactivated_count = 0
        for user in inactive_users:
            user.is_active = False
            user.save()
            deactivated_count += 1
        
        logger.info(f"Deactivated {deactivated_count} inactive Telegram users")
        return f"Deactivated {deactivated_count} inactive Telegram users"
        
    except Exception as exc:
        logger.error(f"Error cleaning up inactive Telegram users: {exc}")
        raise self.retry(exc=exc, countdown=60)
