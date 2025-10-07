"""
WebSocket Consumer для реального времени обновлений задач.
"""

import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from tasks.models import Task, TaskList, TaskTracking
from notifications.models import Notification
from notifications.online_service import OnlineUserService
import logging

logger = logging.getLogger(__name__)
User = get_user_model()


class TaskConsumer(AsyncWebsocketConsumer):
    """WebSocket Consumer для обновлений задач в реальном времени."""
    
    async def connect(self):
        """Подключение к WebSocket."""
        self.room_group_name = 'task_updates'
        self.user = self.scope.get('user')
        
        # Присоединяемся к группе
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Если пользователь аутентифицирован, добавляем его в онлайн
        if self.user and self.user.is_authenticated:
            await self.add_user_online()
        
        # Отправляем приветственное сообщение
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': 'WebSocket connected successfully'
        }))
        
        logger.info(f"WebSocket подключен: {self.channel_name}, пользователь: {self.user}")
    
    async def disconnect(self, close_code):
        """Отключение от WebSocket."""
        # Если пользователь аутентифицирован, удаляем его из онлайн
        if self.user and self.user.is_authenticated:
            await self.remove_user_online()
        
        # Покидаем группу
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        
        logger.info(f"WebSocket отключен: {self.channel_name}, код: {close_code}")
    
    @database_sync_to_async
    def add_user_online(self):
        """Добавить пользователя в онлайн."""
        if self.user and self.user.is_authenticated:
            OnlineUserService.add_online_user(self.user.id)
            logger.info(f"Пользователь {self.user.username} добавлен в онлайн")
    
    @database_sync_to_async
    def remove_user_online(self):
        """Удалить пользователя из онлайн."""
        if self.user and self.user.is_authenticated:
            OnlineUserService.remove_online_user(self.user.id)
            logger.info(f"Пользователь {self.user.username} удален из онлайн")
    
    async def receive(self, text_data):
        """Получение сообщения от клиента."""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'ping':
                # Отвечаем на ping
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'message': 'pong'
                }))
            elif message_type == 'subscribe_task':
                # Подписка на конкретную задачу
                task_id = text_data_json.get('task_id')
                if task_id:
                    await self.subscribe_to_task(task_id)
            elif message_type == 'unsubscribe_task':
                # Отписка от конкретной задачи
                task_id = text_data_json.get('task_id')
                if task_id:
                    await self.unsubscribe_from_task(task_id)
                    
        except json.JSONDecodeError:
            logger.error("Неверный JSON в WebSocket сообщении")
        except Exception as e:
            logger.error(f"Ошибка в receive: {e}")
    
    async def subscribe_to_task(self, task_id):
        """Подписка на обновления конкретной задачи."""
        try:
            task_group_name = f'task_{task_id}'
            await self.channel_layer.group_add(
                task_group_name,
                self.channel_name
            )
            
            await self.send(text_data=json.dumps({
                'type': 'subscribed',
                'task_id': task_id,
                'message': f'Подписан на обновления задачи {task_id}'
            }))
            
        except Exception as e:
            logger.error(f"Ошибка подписки на задачу {task_id}: {e}")
    
    async def unsubscribe_from_task(self, task_id):
        """Отписка от обновлений конкретной задачи."""
        try:
            task_group_name = f'task_{task_id}'
            await self.channel_layer.group_discard(
                task_group_name,
                self.channel_name
            )
            
            await self.send(text_data=json.dumps({
                'type': 'unsubscribed',
                'task_id': task_id,
                'message': f'Отписан от обновлений задачи {task_id}'
            }))
            
        except Exception as e:
            logger.error(f"Ошибка отписки от задачи {task_id}: {e}")
    
    # Методы для отправки различных типов обновлений
    
    async def task_created(self, event):
        """Отправка уведомления о создании задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_created',
            'task': event['task'],
            'message': f"New task created: {event['task']['title']}"
        }))
    
    async def task_updated(self, event):
        """Отправка уведомления об обновлении задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_updated',
            'task': event['task'],
            'message': f"Task updated: {event['task']['title']}"
        }))
    
    async def task_deleted(self, event):
        """Отправка уведомления об удалении задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_deleted',
            'task_id': event['task_id'],
            'message': f"Task deleted: {event['task_id']}"
        }))
    
    async def task_status_changed(self, event):
        """Отправка уведомления об изменении статуса задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_status_changed',
            'task': event['task'],
            'old_status': event['old_status'],
            'new_status': event['new_status'],
            'message': f"Task status changed: {event['old_status']} → {event['new_status']}"
        }))
    
    async def task_assigned(self, event):
        """Отправка уведомления о назначении задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_assigned',
            'task': event['task'],
            'assigned_to': event['assigned_to'],
            'message': f"Task assigned to user: {event['assigned_to']['username']}"
        }))
    
    async def task_tracking_subscribed(self, event):
        """Отправка уведомления о подписке на отслеживание задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_tracking_subscribed',
            'task': event['task'],
            'user': event['user'],
            'message': f"User {event['user']['username']} subscribed to task tracking"
        }))
    
    async def task_tracking_unsubscribed(self, event):
        """Отправка уведомления об отписке от отслеживания задачи."""
        await self.send(text_data=json.dumps({
            'type': 'task_tracking_unsubscribed',
            'task': event['task'],
            'user': event['user'],
            'message': f"User {event['user']['username']} unsubscribed from task tracking"
        }))
    
    async def notification_created(self, event):
        """Отправка уведомления о создании нового уведомления."""
        await self.send(text_data=json.dumps({
            'type': 'notification_created',
            'notification': event['notification'],
            'message': f"Новое уведомление: {event['notification']['title']}"
        }))
    
    async def tasklist_created(self, event):
        """Отправка уведомления о создании списка задач."""
        await self.send(text_data=json.dumps({
            'type': 'tasklist_created',
            'tasklist': event['tasklist'],
            'message': f"New task list created: {event['tasklist']['name']}"
        }))
    
    async def tasklist_updated(self, event):
        """Отправка уведомления об обновлении списка задач."""
        await self.send(text_data=json.dumps({
            'type': 'tasklist_updated',
            'tasklist': event['tasklist'],
            'message': f"Task list updated: {event['tasklist']['name']}"
        }))
    
    async def tasklist_deleted(self, event):
        """Отправка уведомления об удалении списка задач."""
        await self.send(text_data=json.dumps({
            'type': 'tasklist_deleted',
            'tasklist_id': event['tasklist_id'],
            'message': f"Task list deleted: {event['tasklist_id']}"
        }))


class NotificationConsumer(AsyncWebsocketConsumer):
    """WebSocket Consumer для уведомлений пользователя."""
    
    async def connect(self):
        """Подключение к WebSocket для уведомлений."""
        # Получаем пользователя из сессии
        user = self.scope.get('user')
        
        # Для разработки разрешаем подключение без аутентификации
        if not user or user.is_anonymous:
            # В режиме разработки создаем анонимного пользователя
            from django.conf import settings
            if settings.DEBUG:
                self.user = None
                self.room_group_name = 'notifications_anonymous'
            else:
                await self.close()
                return
        else:
            self.user = user
            self.room_group_name = f'notifications_{user.id}'
        
        # Присоединяемся к группе уведомлений пользователя
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Отправляем приветственное сообщение
        if self.user:
            message = f'WebSocket для уведомлений подключен для пользователя {self.user.username}'
        else:
            message = 'WebSocket для уведомлений подключен (анонимный режим)'
            
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': message
        }))
        
        logger.info(f"WebSocket уведомлений подключен: {self.room_group_name}")
    
    async def disconnect(self, close_code):
        """Отключение от WebSocket уведомлений."""
        if hasattr(self, 'room_group_name'):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )
        
        logger.info(f"WebSocket уведомлений отключен для пользователя {getattr(self, 'user', 'unknown')}")
    
    async def receive(self, text_data):
        """Получение сообщения от клиента."""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'message': 'pong'
                }))
            elif message_type == 'mark_notification_read':
                notification_id = text_data_json.get('notification_id')
                if notification_id:
                    await self.mark_notification_as_read(notification_id)
                    
        except json.JSONDecodeError:
            logger.error("Неверный JSON в WebSocket сообщении")
        except Exception as e:
            logger.error(f"Ошибка в receive: {e}")
    
    @database_sync_to_async
    def mark_notification_as_read(self, notification_id):
        """Отметить уведомление как прочитанное."""
        try:
            notification = Notification.objects.filter(
                id=notification_id,
                user=self.user
            ).first()
            
            if notification and not notification.is_read:
                notification.is_read = True
                notification.save()
                
                return True
        except Exception as e:
            logger.error(f"Ошибка при отметке уведомления как прочитанного: {e}")
        
        return False
    
    async def notification_created(self, event):
        """Отправка нового уведомления пользователю."""
        await self.send(text_data=json.dumps({
            'type': 'notification_created',
            'notification': event['notification'],
            'message': f"Новое уведомление: {event['notification']['title']}"
        }))
    
    async def notification_read(self, event):
        """Отправка подтверждения о прочтении уведомления."""
        await self.send(text_data=json.dumps({
            'type': 'notification_read',
            'notification_id': event['notification_id'],
            'message': 'Уведомление отмечено как прочитанное'
        }))
