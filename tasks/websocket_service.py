"""
Утилиты для отправки WebSocket сообщений.
"""

import json
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from tasks.models import Task, TaskList, TaskTracking
from notifications.models import Notification
import logging

logger = logging.getLogger(__name__)
User = get_user_model()


class WebSocketService:
    """Сервис для отправки WebSocket сообщений."""
    
    @staticmethod
    def send_task_created(task):
        """Отправить уведомление о создании задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'status': task.status,
                'priority': task.priority,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'created_at': task.created_at.isoformat(),
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
                'created_by_id': task.created_by.id,
                'created_by_username': task.created_by.username,
                'assigned_to_id': task.assigned_to.id if task.assigned_to else None,
                'assigned_to_username': task.assigned_to.username if task.assigned_to else None,
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_created',
                    'task': task_data
                }
            )
            
            # Отправляем конкретному пользователю, если он назначен
            if task.assigned_to:
                async_to_sync(channel_layer.group_send)(
                    f'notifications_{task.assigned_to.id}',
                    {
                        'type': 'notification_created',
                        'notification': {
                            'id': f'ws_task_{task.id}',
                            'title': 'New task assigned',
                            'message': f'You have been assigned a new task: {task.title}',
                            'type': 'task_assigned',
                            'task_id': task.id,
                            'created_at': task.created_at.isoformat()
                        }
                    }
                )
            
            logger.info(f"WebSocket: sent task creation notification {task.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task creation: {e}")
    
    @staticmethod
    def send_task_updated(task, old_data=None):
        """Отправить уведомление об обновлении задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'status': task.status,
                'priority': task.priority,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'updated_at': task.updated_at.isoformat() if hasattr(task, 'updated_at') else None,
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
                'created_by_id': task.created_by.id,
                'created_by_username': task.created_by.username,
                'assigned_to_id': task.assigned_to.id if task.assigned_to else None,
                'assigned_to_username': task.assigned_to.username if task.assigned_to else None,
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_updated',
                    'task': task_data
                }
            )
            
            # Отправляем конкретным пользователям, отслеживающим задачу
            trackings = TaskTracking.objects.filter(task=task, is_active=True)
            for tracking in trackings:
                async_to_sync(channel_layer.group_send)(
                    f'notifications_{tracking.user.id}',
                    {
                        'type': 'notification_created',
                        'notification': {
                            'id': f'ws_task_update_{task.id}',
                            'title': 'Task updated',
                            'message': f'Task "{task.title}" has been updated',
                            'type': 'task_updated',
                            'task_id': task.id,
                            'created_at': task.updated_at.isoformat() if hasattr(task, 'updated_at') else None
                        }
                    }
                )
            
            logger.info(f"WebSocket: sent task update notification {task.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task update: {e}")
    
    @staticmethod
    def send_task_deleted(task_id):
        """Отправить уведомление об удалении задачи."""
        try:
            channel_layer = get_channel_layer()
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_deleted',
                    'task_id': task_id
                }
            )
            
            logger.info(f"WebSocket: sent task deletion notification {task_id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task deletion: {e}")
    
    @staticmethod
    def send_task_status_changed(task, old_status, new_status):
        """Отправить уведомление об изменении статуса задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'status': task.status,
                'priority': task.priority,
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
                'assigned_to_id': task.assigned_to.id if task.assigned_to else None,
                'assigned_to_username': task.assigned_to.username if task.assigned_to else None,
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_status_changed',
                    'task': task_data,
                    'old_status': old_status,
                    'new_status': new_status
                }
            )
            
            # Отправляем конкретному пользователю, если он назначен
            if task.assigned_to:
                async_to_sync(channel_layer.group_send)(
                    f'notifications_{task.assigned_to.id}',
                    {
                        'type': 'notification_created',
                        'notification': {
                            'id': f'ws_task_status_{task.id}',
                            'title': 'Task status changed',
                            'message': f'Task "{task.title}" status changed: {old_status} → {new_status}',
                            'type': 'task_status_changed',
                            'task_id': task.id,
                            'created_at': task.updated_at.isoformat() if hasattr(task, 'updated_at') else None
                        }
                    }
                )
            
            logger.info(f"WebSocket: sent task status change notification {task.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task status change: {e}")
    
    @staticmethod
    def send_task_assigned(task, assigned_to):
        """Отправить уведомление о назначении задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'status': task.status,
                'priority': task.priority,
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
                'assigned_to_id': assigned_to.id,
                'assigned_to_username': assigned_to.username,
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_assigned',
                    'task': task_data,
                    'assigned_to': {
                        'id': assigned_to.id,
                        'username': assigned_to.username
                    }
                }
            )
            
            # Отправляем конкретному пользователю
            async_to_sync(channel_layer.group_send)(
                f'notifications_{assigned_to.id}',
                {
                    'type': 'notification_created',
                    'notification': {
                        'id': f'ws_task_assigned_{task.id}',
                        'title': 'Task assigned',
                        'message': f'You have been assigned task: {task.title}',
                        'type': 'task_assigned',
                        'task_id': task.id,
                        'created_at': task.updated_at.isoformat() if hasattr(task, 'updated_at') else None
                    }
                }
            )
            
            logger.info(f"WebSocket: sent task assignment notification {task.id} to user {assigned_to.username}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task assignment: {e}")
    
    @staticmethod
    def send_notification_created(notification):
        """Отправить уведомление через WebSocket."""
        try:
            channel_layer = get_channel_layer()
            
            notification_data = {
                'id': notification.id,
                'title': notification.title,
                'message': notification.message,
                'type': notification.notification_type,
                'task_id': notification.task_id,
                'task_title': notification.task_title,
                'is_read': notification.is_read,
                'created_at': notification.created_at.isoformat()
            }
            
            # Отправляем конкретному пользователю
            async_to_sync(channel_layer.group_send)(
                f'notifications_{notification.user.id}',
                {
                    'type': 'notification_created',
                    'notification': notification_data
                }
            )
            
            logger.info(f"WebSocket: sent notification {notification.id} to user {notification.user.username}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification: {e}")
    
    @staticmethod
    def send_task_tracking_subscribed(task, user):
        """Отправить уведомление о подписке на отслеживание задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'status': task.status,
                'priority': task.priority,
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
            }
            
            user_data = {
                'id': user.id,
                'username': user.username
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_tracking_subscribed',
                    'task': task_data,
                    'user': user_data
                }
            )
            
            logger.info(f"WebSocket: sent task tracking subscription notification {task.id} by user {user.username}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task tracking subscription: {e}")
    
    @staticmethod
    def send_task_tracking_unsubscribed(task, user):
        """Отправить уведомление об отписке от отслеживания задачи."""
        try:
            channel_layer = get_channel_layer()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'status': task.status,
                'priority': task.priority,
                'task_list_id': task.task_list.id,
                'task_list_name': task.task_list.name,
            }
            
            user_data = {
                'id': user.id,
                'username': user.username
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'task_tracking_unsubscribed',
                    'task': task_data,
                    'user': user_data
                }
            )
            
            logger.info(f"WebSocket: sent task tracking unsubscription notification {task.id} by user {user.username}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task tracking unsubscription: {e}")
    
    @staticmethod
    def send_tasklist_created(tasklist):
        """Отправить уведомление о создании списка задач."""
        try:
            channel_layer = get_channel_layer()
            
            tasklist_data = {
                'id': tasklist.id,
                'name': tasklist.name,
                'description': tasklist.description,
                'created_at': tasklist.created_at.isoformat(),
                'owner_id': tasklist.owner.id if tasklist.owner else None,
                'owner_username': tasklist.owner.username if tasklist.owner else None,
                'task_count': tasklist.tasks.count(),
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'tasklist_created',
                    'tasklist': tasklist_data
                }
            )
            
            logger.info(f"WebSocket: sent task list creation notification {tasklist.id}")
            print(f"DEBUG WebSocket: sent task list creation notification {tasklist.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task list creation: {e}")
    
    @staticmethod
    def send_tasklist_updated(tasklist):
        """Отправить уведомление об обновлении списка задач."""
        try:
            channel_layer = get_channel_layer()
            
            tasklist_data = {
                'id': tasklist.id,
                'name': tasklist.name,
                'description': tasklist.description,
                'updated_at': tasklist.updated_at.isoformat() if hasattr(tasklist, 'updated_at') else None,
                'owner_id': tasklist.owner.id if tasklist.owner else None,
                'owner_username': tasklist.owner.username if tasklist.owner else None,
            }
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'tasklist_updated',
                    'tasklist': tasklist_data
                }
            )
            
            logger.info(f"WebSocket: sent task list update notification {tasklist.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task list update: {e}")
    
    @staticmethod
    def send_tasklist_deleted(tasklist_id):
        """Отправить уведомление об удалении списка задач."""
        try:
            channel_layer = get_channel_layer()
            
            # Отправляем всем подключенным клиентам
            async_to_sync(channel_layer.group_send)(
                'task_updates',
                {
                    'type': 'tasklist_deleted',
                    'tasklist_id': tasklist_id
                }
            )
            
            logger.info(f"WebSocket: sent task list deletion notification {tasklist_id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for task list deletion: {e}")
    
    @staticmethod
    def send_notification_created(notification):
        """Отправить уведомление о создании нового уведомления."""
        try:
            channel_layer = get_channel_layer()
            
            notification_data = {
                'id': notification.id,
                'title': notification.title,
                'message': notification.message,
                'type': notification.notification_type,
                'is_read': notification.is_read,
                'created_at': notification.created_at.isoformat(),
                'task_id': notification.task_id,
                'task_title': notification.task_title,
            }
            
            # Отправляем конкретному пользователю
            async_to_sync(channel_layer.group_send)(
                f'notifications_{notification.user.id}',
                {
                    'type': 'notification_created',
                    'notification': notification_data
                }
            )
            
            logger.info(f"WebSocket: sent notification creation notification {notification.id}")
            
        except Exception as e:
            logger.error(f"Error sending WebSocket notification for notification creation: {e}")
