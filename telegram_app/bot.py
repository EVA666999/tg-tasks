import os
import sys
import logging
import threading
import time
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from django.conf import settings
import django

# Добавляем путь к проекту в PYTHONPATH
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# Настройка Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'task_manager.settings')
django.setup()

from django.contrib.auth import get_user_model
from telegram_app.models import TelegramUser
from tasks.models import Task

User = get_user_model()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class TaskManagerBot:
    """Telegram бот для управления задачами."""
    
    def __init__(self):
        self.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        self.application = None
        self.running = False
        
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start."""
        user = update.effective_user
        
        try:
            # Проверяем, зарегистрирован ли пользователь
            telegram_user = TelegramUser.objects.filter(telegram_id=user.id).first()
            
            if telegram_user:
                # Создаем клавиатуру с кнопками меню
                keyboard = [
                    [InlineKeyboardButton("📋 Мои задачи", callback_data="menu_tasks"),
                     InlineKeyboardButton("👁️ Отслеживаемые", callback_data="menu_tracked")],
                    [InlineKeyboardButton("📁 Все списки", callback_data="menu_tasklists"),
                     InlineKeyboardButton("👥 Пользователи", callback_data="menu_users")],
                    [InlineKeyboardButton("🔔 Уведомления", callback_data="menu_notifications"),
                     InlineKeyboardButton("📊 Статус", callback_data="menu_status")],
                    [InlineKeyboardButton("❓ Помощь", callback_data="menu_help")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await update.message.reply_text(
                    f"Привет, {telegram_user.user.first_name or telegram_user.user.username}!\n\n"
                    "Добро пожаловать в Менеджер задач!\n\n"
                    "Выберите действие:",
                    reply_markup=reply_markup
                )
            else:
                await update.message.reply_text(
                    "Привет!\n\n"
                    "Для использования бота необходимо зарегистрироваться в веб-приложении.\n\n"
                    "Перейдите по ссылке: http://127.0.0.1:8000/register/\n\n"
                    "После регистрации используйте команду /auth для привязки аккаунта."
                )
                
        except Exception as e:
            logger.error(f"Error in start_command: {e}")
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
    
    async def auth_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /auth для аутентификации."""
        user = update.effective_user
        
        try:
            # Проверяем, не привязан ли уже аккаунт
            telegram_user = TelegramUser.objects.filter(telegram_id=user.id).first()
            
            if telegram_user:
                await update.message.reply_text(
                    "Ваш аккаунт уже привязан!\n\n"
                    "Используйте /tasks для просмотра задач."
                )
                return
            
            # Запрашиваем username для поиска пользователя
            await update.message.reply_text(
                "Для привязки аккаунта введите ваш username из веб-приложения:"
            )
            
            # Сохраняем состояние ожидания username
            context.user_data['waiting_for_username'] = True
            
        except Exception as e:
            logger.error(f"Error in auth_command: {e}")
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
    
    async def handle_username_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка ввода username для аутентификации."""
        user = update.effective_user
        username = update.message.text.strip()
        
        try:
            # Ищем пользователя по username
            django_user = User.objects.filter(username=username).first()
            
            if django_user:
                # Создаем связь с Telegram
                telegram_user, created = TelegramUser.objects.get_or_create(
                    telegram_id=user.id,
                    defaults={
                        'user': django_user,
                        'telegram_username': user.username,
                        'first_name': user.first_name,
                        'last_name': user.last_name,
                    }
                )
                
                if created:
                    await update.message.reply_text(
                        f"Аккаунт успешно привязан!\n\n"
                        f"Добро пожаловать, {django_user.first_name or django_user.username}!\n\n"
                        "Теперь вы можете использовать команду /tasks для просмотра ваших задач."
                    )
                else:
                    await update.message.reply_text(
                        "Аккаунт уже был привязан ранее."
                    )
            else:
                await update.message.reply_text(
                    f"Пользователь с username '{username}' не найден.\n\n"
                    "Убедитесь, что вы правильно ввели username из веб-приложения.\n"
                    "Попробуйте еще раз или зарегистрируйтесь: http://127.0.0.1:8000/register/"
                )
            
            # Сбрасываем состояние
            context.user_data['waiting_for_username'] = False
            
        except Exception as e:
            logger.error(f"Error in handle_username_input: {e}")
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
            context.user_data['waiting_for_username'] = False
    
    async def tasks_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /tasks для просмотра задач."""
        user = update.effective_user
        
        try:
            # Проверяем, привязан ли аккаунт
            telegram_user = TelegramUser.objects.filter(telegram_id=user.id).first()
            
            if not telegram_user:
                await update.message.reply_text(
                    "Сначала привяжите ваш аккаунт командой /auth"
                )
                return
            
            # Получаем задачи пользователя
            tasks = Task.objects.filter(assigned_to=telegram_user.user)
            
            if not tasks.exists():
                await update.message.reply_text(
                    "У вас пока нет назначенных задач.\n\n"
                    "Задачи появятся здесь, когда вам их назначат в веб-приложении."
                )
                return
            
            # Формируем сообщение с задачами
            message = "Ваши задачи:\n\n"
            
            for i, task in enumerate(tasks[:10], 1):  # Показываем максимум 10 задач
                status_emoji = {
                    'pending': '⏳',
                    'in_progress': '🔄',
                    'completed': '✅',
                    'cancelled': '❌'
                }.get(task.status, '📝')
                
                priority_emoji = {
                    'low': '🟢',
                    'medium': '🟡',
                    'high': '🔴'
                }.get(task.priority, '🟡')
                
                due_date_str = ""
                if task.due_date:
                    due_date_str = f"\nСрок: {task.due_date.strftime('%d.%m.%Y %H:%M')}"
                
                message += f"{i}. {status_emoji} {priority_emoji} {task.title}\n"
                message += f"   {task.task_list.name}{due_date_str}\n\n"
            
            if tasks.count() > 10:
                message += f"... и еще {tasks.count() - 10} задач"
            
            await update.message.reply_text(message)
            
        except Exception as e:
            logger.error(f"Error in tasks_command: {e}")
            await update.message.reply_text("Произошла ошибка при получении задач.")
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик нажатий на кнопки."""
        query = update.callback_query
        await query.answer()
        
        try:
            # Обработка кнопок меню
            if query.data.startswith('menu_'):
                telegram_user = TelegramUser.objects.filter(telegram_id=query.from_user.id).first()
                if not telegram_user:
                    await query.edit_message_text("Аккаунт не привязан. Используйте /auth")
                    return
                
                if query.data == 'menu_tasks':
                    await self.handle_menu_tasks(query, telegram_user)
                elif query.data == 'menu_tracked':
                    await self.handle_menu_tracked(query, telegram_user)
                elif query.data == 'menu_tasklists':
                    await self.handle_menu_tasklists(query, telegram_user)
                elif query.data == 'menu_notifications':
                    await self.handle_menu_notifications(query, telegram_user)
                elif query.data == 'menu_status':
                    await self.handle_menu_status(query, telegram_user)
                elif query.data == 'menu_help':
                    await self.handle_menu_help(query, telegram_user)
                elif query.data == 'menu_main':
                    await self.handle_menu_main(query, telegram_user)
                return
            
        except Exception as e:
            logger.error(f"Error in button_callback: {e}")
            await query.edit_message_text("Произошла ошибка при обработке запроса.")
    
    async def handle_menu_tasks(self, query, telegram_user):
        """Обработка кнопки 'Мои задачи'."""
        try:
            tasks = Task.objects.filter(assigned_to=telegram_user.user).order_by('-created_at')
            
            if not tasks.exists():
                keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text(
                    "У вас нет назначенных задач.\n\n"
                    "Задачи назначаются в веб-приложении: http://127.0.0.1:8000/dashboard/",
                    reply_markup=reply_markup
                )
                return
            
            message = f"📋 Ваши задачи ({tasks.count()}):\n\n"
            
            for i, task in enumerate(tasks[:10], 1):
                status_emoji = {
                    'pending': '⏳',
                    'in_progress': '🔄',
                    'completed': '✅',
                    'cancelled': '❌'
                }.get(task.status, '📝')
                
                priority_emoji = {
                    'low': '🟢',
                    'medium': '🟡',
                    'high': '🔴'
                }.get(task.priority, '🟡')
                
                due_date_str = ""
                if task.due_date:
                    due_date_str = f"\nСрок: {task.due_date.strftime('%d.%m.%Y %H:%M')}"
                
                message += f"{i}. {status_emoji} {priority_emoji} {task.title}\n"
                message += f"   {task.task_list.name}{due_date_str}\n\n"
            
            if tasks.count() > 10:
                message += f"... и еще {tasks.count() - 10} задач"
            
            keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in handle_menu_tasks: {e}")
            await query.edit_message_text("Произошла ошибка при получении задач.")
    
    async def handle_menu_tracked(self, query, telegram_user):
        """Обработка кнопки 'Отслеживаемые'."""
        try:
            from tasks.models import TaskTracking
            trackings = TaskTracking.objects.filter(user=telegram_user.user, is_active=True)
            
            if not trackings.exists():
                keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text(
                    "Вы не отслеживаете ни одной задачи.\n\n"
                    "Подпишитесь на отслеживание в веб-приложении: http://127.0.0.1:8000/dashboard/",
                    reply_markup=reply_markup
                )
                return
            
            message = f"👁️ Отслеживаемые задачи ({trackings.count()}):\n\n"
            
            for i, tracking in enumerate(trackings[:10], 1):
                task = tracking.task
                status_emoji = {
                    'pending': '⏳',
                    'in_progress': '🔄',
                    'completed': '✅',
                    'cancelled': '❌'
                }.get(task.status, '📝')
                
                priority_emoji = {
                    'low': '🟢',
                    'medium': '🟡',
                    'high': '🔴'
                }.get(task.priority, '🟡')
                
                due_date_str = ""
                if task.due_date:
                    due_date_str = f"\nСрок: {task.due_date.strftime('%d.%m.%Y %H:%M')}"
                
                message += f"{i}. {status_emoji} {priority_emoji} {task.title}\n"
                message += f"   {task.task_list.name}{due_date_str}\n"
                message += f"   Тип отслеживания: {tracking.get_tracking_type_display_ru()}\n\n"
            
            if trackings.count() > 10:
                message += f"... и еще {trackings.count() - 10} задач"
            
            keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in handle_menu_tracked: {e}")
            await query.edit_message_text("Произошла ошибка при получении отслеживаемых задач.")
    
    async def handle_menu_tasklists(self, query, telegram_user):
        """Обработка кнопки 'Все списки'."""
        try:
            from tasks.models import TaskList
            task_lists = TaskList.objects.all().order_by('-created_at')
            
            if not task_lists:
                await query.edit_message_text("📋 Списки задач не найдены")
                return
            
            message = "📋 <b>Все списки задач:</b>\n\n"
            
            for task_list in task_lists[:10]:  # Ограничиваем до 10 списков
                task_count = task_list.tasks.count()
                owner_name = task_list.owner.username if task_list.owner else "Не назначен"
                
                message += f"📁 <b>{task_list.name}</b>\n"
                message += f"   👤 Владелец: {owner_name}\n"
                message += f"   📊 Задач: {task_count}\n"
                message += f"   📅 Создан: {task_list.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
            
            # Добавляем кнопку возврата в меню
            keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, parse_mode='HTML', reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Ошибка в handle_menu_tasklists: {e}")
            await query.edit_message_text("❌ Ошибка при получении списков задач")
    
    async def handle_menu_notifications(self, query, telegram_user):
        """Обработка кнопки 'Уведомления'."""
        try:
            from notifications.models import Notification
            notifications = Notification.objects.filter(user=telegram_user.user).order_by('-created_at')[:10]
            
            if not notifications:
                await query.edit_message_text("🔔 У вас нет уведомлений")
                return
            
            message = "🔔 <b>Ваши уведомления:</b>\n\n"
            
            for notification in notifications:
                status_icon = "🔴" if not notification.is_read else "⚪"
                telegram_icon = "📱" if notification.sent_via_telegram else "🌐"
                
                message += f"{status_icon} <b>{notification.title}</b>\n"
                message += f"   📝 {notification.message[:100]}{'...' if len(notification.message) > 100 else ''}\n"
                message += f"   📅 {notification.created_at.strftime('%d.%m.%Y %H:%M')}\n"
                message += f"   {telegram_icon} {'Telegram' if notification.sent_via_telegram else 'Веб'}\n\n"
            
            # Создаем клавиатуру с действиями
            keyboard = [
                [InlineKeyboardButton("📖 Отметить все как прочитанные", callback_data="mark_all_read")],
                [InlineKeyboardButton("🔄 Обновить", callback_data="refresh_notifications")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, parse_mode='HTML', reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Ошибка в handle_menu_notifications: {e}")
            await query.edit_message_text("❌ Ошибка при получении уведомлений")
    
    async def handle_menu_status(self, query, telegram_user):
        """Обработка кнопки 'Статус'."""
        try:
            status_text = f"📊 Статус системы:\n\n"
            status_text += f"🔄 Автоматическая проверка: {'Включена' if self.running else 'Отключена'}\n"
            status_text += f"⏰ Интервал проверки: 65 сек\n"
            status_text += f"⚠️ Предупреждения за: 12 ч до срока\n"
            status_text += f"📝 Уведомления о просрочке: Включены\n"
            status_text += f"🔔 Предупреждения: Включены\n\n"
            
            # Статистика пользователя
            tasks_count = Task.objects.filter(assigned_to=telegram_user.user).count()
            from tasks.models import TaskTracking
            tracked_count = TaskTracking.objects.filter(user=telegram_user.user, is_active=True).count()
            
            status_text += f"👤 Ваша статистика:\n"
            status_text += f"📋 Назначенных задач: {tasks_count}\n"
            status_text += f"👁️ Отслеживаемых задач: {tracked_count}\n"
            
            keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(status_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in handle_menu_status: {e}")
            await query.edit_message_text("Произошла ошибка при получении статуса.")
    
    async def handle_menu_help(self, query, telegram_user):
        """Обработка кнопки 'Помощь'."""
        help_text = "❓ Справка по командам:\n\n"
        help_text += "/start - Начать работу с ботом\n"
        help_text += "/auth - Авторизация в системе\n"
        help_text += "/tasks - Просмотр назначенных задач\n"
        help_text += "/track - Просмотр отслеживаемых задач\n"
        help_text += "/status - Статус автоматической проверки\n"
        help_text += "/help - Показать эту справку\n\n"
        help_text += "🌐 Веб-приложение: http://127.0.0.1:8000/dashboard/"
        
        keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="menu_main")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(help_text, reply_markup=reply_markup)
    
    async def handle_menu_main(self, query, telegram_user):
        """Обработка кнопки 'Главное меню'."""
        keyboard = [
            [InlineKeyboardButton("📋 Мои задачи", callback_data="menu_tasks"),
             InlineKeyboardButton("👁️ Отслеживаемые", callback_data="menu_tracked")],
            [InlineKeyboardButton("📁 Все списки", callback_data="menu_tasklists"),
             InlineKeyboardButton("👥 Пользователи", callback_data="menu_users")],
            [InlineKeyboardButton("🔔 Уведомления", callback_data="menu_notifications"),
             InlineKeyboardButton("📊 Статус", callback_data="menu_status")],
            [InlineKeyboardButton("❓ Помощь", callback_data="menu_help")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"🏠 Главное меню\n\n"
            f"Привет, {telegram_user.user.first_name or telegram_user.user.username}!\n\n"
            "Выберите действие:",
            reply_markup=reply_markup
        )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик обычных сообщений."""
        if context.user_data.get('waiting_for_username'):
            await self.handle_username_input(update, context)
        else:
            await update.message.reply_text(
                "Используйте команды для взаимодействия с ботом.\n"
                "Введите /help для просмотра доступных команд."
            )
    
    def setup_handlers(self):
        """Настройка обработчиков команд."""
        # Команды
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("auth", self.auth_command))
        self.application.add_handler(CommandHandler("tasks", self.tasks_command))
        
        # Обработчик кнопок
        self.application.add_handler(CallbackQueryHandler(self.button_callback))
        
        # Обработчик сообщений
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
    
    async def run(self):
        """Запуск бота."""
        if not self.bot_token:
            logger.error("TELEGRAM_BOT_TOKEN not found in environment variables")
            return
        
        try:
            # Создаем application без JobQueue
            self.application = Application.builder().token(self.bot_token).job_queue(None).build()
            
            # Настраиваем обработчики
            self.setup_handlers()
            
            # Запускаем бота
            logger.info("🤖 Telegram бот запущен")
            await self.application.run_polling()
            
        except Exception as e:
            logger.error(f"Ошибка при запуске бота: {e}")
            raise


def send_telegram_message(telegram_id: int, message: str) -> bool:
    """
    Отправить сообщение пользователю в Telegram.
    
    Args:
        telegram_id: ID пользователя в Telegram
        message: Текст сообщения
        
    Returns:
        bool: True если сообщение отправлено успешно, False в противном случае
    """
    try:
        bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not bot_token:
            logger.error("TELEGRAM_BOT_TOKEN not found in environment variables")
            return False
        
        import requests
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        data = {
            'chat_id': telegram_id,
            'text': message,
            'parse_mode': 'HTML'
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