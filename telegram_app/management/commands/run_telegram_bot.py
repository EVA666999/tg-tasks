from django.core.management.base import BaseCommand
import asyncio
import threading
from telegram_app.bot import TaskManagerBot


class Command(BaseCommand):
    """
    Команда для запуска Telegram бота.
    
    Использование:
    python manage.py run_telegram_bot
    """
    
    help = 'Запуск Telegram бота для управления задачами'
    
    def handle(self, *args, **options):
        """Запуск бота."""
        self.stdout.write(
            self.style.SUCCESS('🤖 Запуск Telegram бота...')
        )
        
        def run_bot():
            """Запуск бота в отдельном потоке."""
            try:
                bot = TaskManagerBot()
                asyncio.run(bot.run())
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'❌ Ошибка запуска бота: {e}')
                )
        
        try:
            # Запускаем бота в отдельном потоке
            bot_thread = threading.Thread(target=run_bot, daemon=True)
            bot_thread.start()
            
            # Ждем завершения потока
            bot_thread.join()
            
        except KeyboardInterrupt:
            self.stdout.write(
                self.style.WARNING('🛑 Остановка бота по запросу пользователя')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ Ошибка запуска бота: {e}')
            )
            raise
