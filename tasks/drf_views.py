from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.db import models
from .models import TaskList, Task, TaskTracking
from .serializers import (
    TaskListSerializer, TaskSerializer, UserSerializer, 
    TelegramAuthSerializer, TaskTrackingSerializer, CreateTaskTrackingSerializer
)
from notifications.models import Notification
from notifications.notification_service import NotificationService
from .websocket_service import WebSocketService
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class TaskListViewSet(viewsets.ModelViewSet):
    """ViewSet для списков задач."""
    queryset = TaskList.objects.all()  # Добавляем queryset для DRF
    serializer_class = TaskListSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Возвращает все списки задач для всех пользователей."""
        return TaskList.objects.all().order_by('-created_at')
    
    def perform_create(self, serializer):
        """Автоматически назначает создателя списка."""
        task_list = serializer.save(owner=self.request.user)
        
        # WebSocket уведомление отправляется через api_create_task_list
        # Не нужно дублировать здесь
    
    def perform_update(self, serializer):
        """Обновление списка задач."""
        task_list = serializer.save()
        # WebSocket уведомления для списков задач отключены
    
    def perform_destroy(self, instance):
        """Удаление списка задач."""
        # WebSocket уведомления для списков задач отключены
        instance.delete()


class TaskViewSet(viewsets.ModelViewSet):
    """ViewSet для задач."""
    queryset = Task.objects.all()  # Добавляем queryset для DRF
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Возвращает все задачи для всех пользователей."""
        return Task.objects.all().order_by('-created_at')
    
    def perform_create(self, serializer):
        """Создание задачи с отправкой уведомлений."""
        task = serializer.save()
        
        # Отправляем уведомление, если задача назначена другому пользователю
        if task.assigned_to and task.assigned_to != self.request.user:
            try:
                notification_service.notify_task_assigned(task, task.assigned_to)
            except Exception as e:
                logger.error(f"Failed to send notification: {e}")
        
        # Отправляем WebSocket уведомление о создании задачи
        try:
            WebSocketService.send_task_created(task)
        except Exception as e:
            logger.error(f"Failed to send WebSocket notification: {e}")
    
    @action(detail=True, methods=['post'])
    def mark_completed(self, request, pk=None):
        """Отметить задачу как выполненную."""
        task = self.get_object()
        
        # Любой пользователь может изменять задачи
        # (можно добавить более сложную логику прав при необходимости)
        
        old_status = task.status
        task.status = 'completed'
        task.save()
        
        # Отправляем WebSocket уведомление об изменении статуса
        try:
            WebSocketService.send_task_status_changed(task, old_status, 'completed')
        except Exception as e:
            logger.error(f"Failed to send WebSocket notification: {e}")
        
        serializer = self.get_serializer(task)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_in_progress(self, request, pk=None):
        """Отметить задачу как выполняемую."""
        task = self.get_object()
        
        # Любой пользователь может изменять задачи
        # (можно добавить более сложную логику прав при необходимости)
        
        old_status = task.status
        task.status = 'in_progress'
        task.save()
        
        # Отправляем WebSocket уведомление об изменении статуса
        try:
            WebSocketService.send_task_status_changed(task, old_status, 'in_progress')
        except Exception as e:
            logger.error(f"Failed to send WebSocket notification: {e}")
        
        serializer = self.get_serializer(task)
        return Response(serializer.data)
    
    def perform_update(self, serializer):
        """Обновление задачи с отправкой WebSocket уведомлений."""
        task = serializer.save()
        
        # Отправляем WebSocket уведомление об обновлении задачи
        try:
            WebSocketService.send_task_updated(task)
        except Exception as e:
            logger.error(f"Failed to send WebSocket notification: {e}")
    
    def perform_destroy(self, instance):
        """Удаление задачи с отправкой WebSocket уведомлений."""
        task_id = instance.id
        
        # Отправляем WebSocket уведомление об удалении задачи
        try:
            WebSocketService.send_task_deleted(task_id)
        except Exception as e:
            logger.error(f"Failed to send WebSocket notification: {e}")
        
        instance.delete()
    
    @action(detail=False, methods=['get'])
    def my_tasks(self, request):
        """Получить задачи, назначенные текущему пользователю."""
        tasks = Task.objects.filter(assigned_to=request.user)
        serializer = self.get_serializer(tasks, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def created_tasks(self, request):
        """Получить задачи, созданные текущим пользователем."""
        tasks = Task.objects.all()
        serializer = self.get_serializer(tasks, many=True)
        return Response(serializer.data)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet для пользователей."""
    queryset = User.objects.all()  # Добавляем queryset для DRF
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Возвращает всех пользователей для выбора исполнителей."""
        return User.objects.filter(is_active=True)


class TelegramAuthViewSet(viewsets.ViewSet):
    """ViewSet для аутентификации через Telegram."""
    permission_classes = []  # Без аутентификации для первоначального входа
    
    @action(detail=False, methods=['post'])
    def authenticate(self, request):
        """Аутентификация пользователя через Telegram."""
        serializer = TelegramAuthSerializer(data=request.data)
        
        if serializer.is_valid():
            telegram_id = serializer.validated_data['telegram_id']
            username = serializer.validated_data.get('username', '')
            
            try:
                # Ищем пользователя по telegram_id или username
                user = User.objects.filter(
                    models.Q(username=username) | 
                    models.Q(email__icontains=username)
                ).first()
                
                if user:
                    # Создаем или обновляем токен
                    from rest_framework.authtoken.models import Token
                    token, created = Token.objects.get_or_create(user=user)
                    
                    return Response({
                        'success': True,
                        'token': token.key,
                        'user': UserSerializer(user).data,
                        'message': 'Успешная аутентификация'
                    })
                else:
                    return Response({
                        'success': False,
                        'message': 'Пользователь не найден. Зарегистрируйтесь в веб-приложении.'
                    }, status=status.HTTP_404_NOT_FOUND)
                    
            except Exception as e:
                logger.error(f"Telegram auth error: {e}")
                return Response({
                    'success': False,
                    'message': 'Ошибка аутентификации'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet для уведомлений."""
    queryset = Notification.objects.all()  # Добавляем queryset для DRF
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Возвращает уведомления текущего пользователя."""
        return Notification.objects.filter(user=self.request.user)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Отметить уведомление как прочитанное."""
        notification = self.get_object()
        notification.mark_as_read()
        
        return Response({'success': True, 'message': 'Уведомление отмечено как прочитанное'})
    
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """Отметить все уведомления как прочитанные."""
        count = notification_service.mark_all_notifications_as_read(request.user)
        
        return Response({
            'success': True, 
            'message': f'Отмечено как прочитанные: {count} уведомлений',
            'count': count
        })


class TaskTrackingViewSet(viewsets.ModelViewSet):
    """ViewSet для отслеживания задач."""
    queryset = TaskTracking.objects.all()  # Добавляем queryset для DRF
    serializer_class = TaskTrackingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Получить отслеживания текущего пользователя."""
        return TaskTracking.objects.filter(user=self.request.user)
    
    def get_serializer_class(self):
        """Выбрать сериализатор в зависимости от действия."""
        if self.action == 'create':
            return CreateTaskTrackingSerializer
        return TaskTrackingSerializer
    
    def create(self, request, *args, **kwargs):
        """Подписаться на отслеживание задачи."""
        logger.info(f"TaskTrackingViewSet.create called by user {request.user.username}")
        logger.info(f"Request data: {request.data}")
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        logger.info(f"Serializer validated successfully")
        
        # Проверяем, не отслеживает ли уже пользователь эту задачу
        task = serializer.validated_data['task']
        existing_tracking = TaskTracking.objects.filter(
            user=request.user,
            task=task
        ).first()
        
        if existing_tracking:
            if existing_tracking.is_active:
                return Response({
                    'success': False,
                    'message': 'Вы уже отслеживаете эту задачу'
                }, status=status.HTTP_400_BAD_REQUEST)
            else:
                # Активируем существующее отслеживание
                existing_tracking.is_active = True
                existing_tracking.tracking_type = serializer.validated_data['tracking_type']
                existing_tracking.save()
                
                # Отправляем уведомление о подписке
                try:
                    logger.info(f"Sending tracking subscription notification for task {task.id} to user {request.user.username}")
                    NotificationService.send_notification(
                        user_id=request.user.id,
                        task_id=task.id,
                        task_title=task.title,
                        notification_type='task_tracking_subscribed',
                        title='Подписка на задачу',
                        message=f'Вы подписались на отслеживание задачи: "{task.title}"'
                    )
                    logger.info(f"Tracking subscription notification sent successfully")
                except Exception as e:
                    logger.error(f"Failed to send tracking subscription notification: {e}")
                    import traceback
                    logger.error(f"Traceback: {traceback.format_exc()}")
                
                # Отправляем WebSocket уведомление о подписке
                try:
                    WebSocketService.send_task_tracking_subscribed(task, request.user)
                except Exception as e:
                    logger.error(f"Failed to send WebSocket tracking subscription notification: {e}")
                
                return Response({
                    'success': True,
                    'message': 'Отслеживание задачи активировано',
                    'tracking': TaskTrackingSerializer(existing_tracking).data
                })
        
        # Создаем новое отслеживание
        tracking = serializer.save()
        
        # Отправляем уведомление о подписке
        try:
            logger.info(f"Sending tracking subscription notification for task {task.id} to user {request.user.username}")
            NotificationService.send_notification(
                user_id=request.user.id,
                task_id=task.id,
                task_title=task.title,
                notification_type='task_tracking_subscribed',
                title='Подписка на задачу',
                message=f'Вы подписались на отслеживание задачи: "{task.title}"'
            )
            logger.info(f"Tracking subscription notification sent successfully")
        except Exception as e:
            logger.error(f"Failed to send tracking subscription notification: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
        
        # Отправляем WebSocket уведомление о подписке
        try:
            WebSocketService.send_task_tracking_subscribed(task, request.user)
        except Exception as e:
            logger.error(f"Failed to send WebSocket tracking subscription notification: {e}")
        
        return Response({
            'success': True,
            'message': 'Вы подписались на отслеживание задачи',
            'tracking': TaskTrackingSerializer(tracking).data
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'])
    def unsubscribe(self, request, pk=None):
        """Отписаться от отслеживания задачи."""
        tracking = get_object_or_404(TaskTracking, pk=pk, user=request.user)
        
        if not tracking.is_active:
            return Response({
                'success': False,
                'message': 'Вы уже не отслеживаете эту задачу'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        tracking.is_active = False
        tracking.save()
        
        # Отправляем уведомление об отписке
        try:
            notification_service.notify_task_tracking_subscription(
                task=tracking.task,
                user=request.user,
                action='unsubscribed'
            )
        except Exception as e:
            logger.error(f"Failed to send tracking unsubscription notification: {e}")
        
        # Отправляем WebSocket уведомление об отписке
        try:
            WebSocketService.send_task_tracking_unsubscribed(tracking.task, request.user)
        except Exception as e:
            logger.error(f"Failed to send WebSocket tracking unsubscription notification: {e}")
        
        return Response({
            'success': True,
            'message': 'Вы отписались от отслеживания задачи'
        })
    
    @action(detail=False, methods=['get'])
    def my_tracked_tasks(self, request):
        """Получить все отслеживаемые пользователем задачи."""
        trackings = self.get_queryset().filter(is_active=True)
        serializer = self.get_serializer(trackings, many=True)
        
        return Response({
            'success': True,
            'trackings': serializer.data,
            'count': trackings.count()
        })
    
    @action(detail=False, methods=['get'])
    def task_trackers(self, request):
        """Получить всех пользователей, отслеживающих конкретную задачу."""
        task_id = request.query_params.get('task_id')
        if not task_id:
            return Response({
                'success': False,
                'message': 'Не указан ID задачи'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            task = Task.objects.get(id=task_id)
        except Task.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Задача не найдена'
            }, status=status.HTTP_404_NOT_FOUND)
        
        trackers = TaskTracking.objects.filter(task=task, is_active=True)
        serializer = self.get_serializer(trackers, many=True)
        
        return Response({
            'success': True,
            'task': TaskSerializer(task).data,
            'trackers': serializer.data,
            'count': trackers.count()
        })
