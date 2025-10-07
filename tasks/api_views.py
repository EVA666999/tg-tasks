from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import TaskList, Task
from notifications.notification_service import NotificationService
from .websocket_service import WebSocketService
import json

User = get_user_model()


def is_task_tracked(task, user):
    """
    Проверяет, отслеживает ли пользователь данную задачу.
    """
    from tasks.models import TaskTracking
    return TaskTracking.objects.filter(
        user=user,
        task=task,
        is_active=True
    ).exists()


@csrf_exempt
@require_http_methods(["GET"])
def api_task_lists(request):
    """
    API endpoint для получения списков задач пользователя.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    task_lists = TaskList.objects.all().order_by('-created_at')
    
    return JsonResponse({
        'success': True,
        'task_lists': [
            {
                'id': task_list.id,
                'name': task_list.name,
                'description': task_list.description,
                'created_at': task_list.created_at.isoformat(),
                'task_count': task_list.tasks.count()
            }
            for task_list in task_lists
        ]
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_create_task_list(request):
    """
    API endpoint для создания нового списка задач.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        data = json.loads(request.body)
        name = data.get('name')
        description = data.get('description', '')
        
        if not name:
            return JsonResponse({
                'success': False,
                'message': 'Название списка обязательно'
            }, status=400)
        
        task_list = TaskList.objects.create(
            name=name,
            description=description,
            owner=request.user
        )
        
        # WebSocket уведомления для списков задач отключены
        # Списки задач не синхронизируются в реальном времени
        
        return JsonResponse({
            'success': True,
            'message': 'Список задач успешно создан',
            'task_list': {
                'id': task_list.id,
                'name': task_list.name,
                'description': task_list.description,
                'created_at': task_list.created_at.isoformat(),
                'task_count': 0
            }
        }, status=201)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Неверный формат JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def api_tasks(request, task_list_id):
    """
    API endpoint для получения задач из конкретного списка.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        task_list = get_object_or_404(TaskList, id=task_list_id)
        tasks = task_list.tasks.all()
        
        return JsonResponse({
            'success': True,
            'task_list': {
                'id': task_list.id,
                'name': task_list.name,
                'description': task_list.description
            },
            'tasks': [
                {
                    'id': task.id,
                    'title': task.title,
                    'description': task.description,
                    'priority': task.priority,
                    'status': task.status,
                    'assigned_to': {
                        'id': task.assigned_to.id,
                        'username': task.assigned_to.username,
                        'first_name': task.assigned_to.first_name,
                        'last_name': task.assigned_to.last_name
                    } if task.assigned_to else None,
                    'due_date': task.due_date.isoformat() if task.due_date else None,
                    'created_at': task.created_at.isoformat(),
                    'updated_at': task.updated_at.isoformat(),
                    'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                    'is_overdue': task.is_overdue(),
                    'is_tracked': is_task_tracked(task, request.user)
                }
                for task in tasks
            ]
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def api_create_task(request, task_list_id):
    """
    API endpoint для создания новой задачи.
    """
    print(f"Creating task for task_list_id: {task_list_id}")
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        task_list = get_object_or_404(TaskList, id=task_list_id)
        data = json.loads(request.body)
        
        title = data.get('title')
        description = data.get('description', '')
        priority = data.get('priority', 'medium')
        assigned_to_id = data.get('assigned_to_id')
        due_date_str = data.get('due_date')
        
        if not title:
            return JsonResponse({
                'success': False,
                'message': 'Заголовок задачи обязателен'
            }, status=400)
        
        # Валидация приоритета
        if priority not in ['low', 'medium', 'high']:
            priority = 'medium'
        
        # Получение исполнителясс
        assigned_to = None
        if assigned_to_id:
            try:
                assigned_to = User.objects.get(id=assigned_to_id)
            except User.DoesNotExist:
                pass
        
        # Парсинг даты
        due_date = None
        if due_date_str:
            try:
                # Парсим naive datetime и делаем его aware
                naive_dt = timezone.datetime.fromisoformat(due_date_str.replace('Z', ''))
                due_date = timezone.make_aware(naive_dt)
            except ValueError:
                pass
        
        task = Task.objects.create(
            title=title,
            description=description,
            task_list=task_list,
            assigned_to=assigned_to,
            created_by=request.user,
            priority=priority,
            due_date=due_date
        )
        
        # Отправляем уведомление о назначении задачи (даже если назначается самому себе)
        if assigned_to:
            try:
                print(f"DEBUG: Отправляем уведомление о назначении задачи {task.id} пользователю {assigned_to.username}")
                NotificationService.send_task_assigned_notification(task, assigned_to)
            except Exception as e:
                import traceback
                print(f"Failed to send notification: {e}")
                print(f"Traceback: {traceback.format_exc()}")
        else:
            print(f"DEBUG: Уведомление о назначении НЕ отправляется (assigned_to=None)")
        
        # Отправляем WebSocket уведомление о создании задачи
        try:
            from tasks.websocket_service import WebSocketService
            WebSocketService.send_task_created(task)
        except Exception as e:
            import traceback
            print(f"Failed to send WebSocket notification: {e}")
            print(f"Traceback: {traceback.format_exc()}")
        
        return JsonResponse({
            'success': True,
            'message': 'Задача успешно создана',
            'task': {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'status': task.status,
                'assigned_to': {
                    'id': task.assigned_to.id,
                    'username': task.assigned_to.username,
                    'first_name': task.assigned_to.first_name,
                    'last_name': task.assigned_to.last_name
                } if task.assigned_to else None,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'created_at': task.created_at.isoformat(),
                'updated_at': task.updated_at.isoformat(),
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'is_overdue': task.is_overdue(),
                'is_tracked': is_task_tracked(task, request.user)
            }
        }, status=201)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Неверный формат JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["PUT"])
def api_update_task(request, task_id):
    """
    API endpoint для обновления задачи.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        task = get_object_or_404(Task, id=task_id)
        data = json.loads(request.body)
        
        # Обновление полей
        if 'title' in data:
            task.title = data['title']
        if 'description' in data:
            task.description = data['description']
        if 'priority' in data and data['priority'] in ['low', 'medium', 'high']:
            task.priority = data['priority']
        if 'status' in data and data['status'] in ['pending', 'in_progress', 'completed', 'cancelled']:
            task.status = data['status']
        if 'assigned_to_id' in data:
            if data['assigned_to_id']:
                try:
                    task.assigned_to = User.objects.get(id=data['assigned_to_id'])
                except User.DoesNotExist:
                    task.assigned_to = None
            else:
                task.assigned_to = None
        if 'due_date' in data:
            if data['due_date']:
                try:
                    # Парсим naive datetime и делаем его aware
                    naive_dt = timezone.datetime.fromisoformat(data['due_date'].replace('Z', ''))
                    task.due_date = timezone.make_aware(naive_dt)
                except ValueError:
                    pass
            else:
                task.due_date = None
        
        # Сохраняем старые данные для сравнения
        old_status = task.status
        
        task.save()
        
        # Отправляем WebSocket уведомление об обновлении задачи
        try:
            WebSocketService.send_task_updated(task)
        except Exception as e:
            import traceback
            print(f"Failed to send WebSocket notification: {e}")
            print(f"Traceback: {traceback.format_exc()}")
        
        # Отправляем специальные уведомления для изменения статуса
        if 'status' in data and old_status != task.status:
            try:
                WebSocketService.send_task_status_changed(task, old_status, task.status)
            except Exception as e:
                import traceback
                print(f"Failed to send status change notification: {e}")
                print(f"Traceback: {traceback.format_exc()}")
        
        # Отправляем уведомление о назначении задачи
        if 'assigned_to_id' in data and task.assigned_to and task.assigned_to != request.user:
            try:
                NotificationService.send_task_assigned_notification(task, task.assigned_to)
            except Exception as e:
                import traceback
                print(f"Failed to send assignment notification: {e}")
                print(f"Traceback: {traceback.format_exc()}")
        
        # Уведомляем отслеживающих пользователей об изменениях
        try:
            changes = []
            if 'status' in data:
                changes.append(f'Статус изменен на: {task.get_status_display()}')
            if 'assigned_to_id' in data:
                assigned_name = task.assigned_to.username if task.assigned_to else 'Не назначен'
                changes.append(f'Исполнитель изменен на: {assigned_name}')
            if 'due_date' in data:
                due_date_str = task.due_date.strftime('%d.%m.%Y %H:%M') if task.due_date else 'Не установлен'
                changes.append(f'Срок выполнения изменен на: {due_date_str}')
            
            if changes:
                change_description = '\n'.join(changes)
                notification_service.notify_task_trackers(
                    task, 
                    'status_change', 
                    change_description
                )
        except Exception as e:
            import traceback
            print(f"Failed to send tracking notifications: {e}")
            print(f"Traceback: {traceback.format_exc()}")
        
        return JsonResponse({
            'success': True,
            'message': 'Задача успешно обновлена',
            'task': {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'status': task.status,
                'assigned_to': {
                    'id': task.assigned_to.id,
                    'username': task.assigned_to.username,
                    'first_name': task.assigned_to.first_name,
                    'last_name': task.assigned_to.last_name
                } if task.assigned_to else None,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'created_at': task.created_at.isoformat(),
                'updated_at': task.updated_at.isoformat(),
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'is_overdue': task.is_overdue(),
                'is_tracked': is_task_tracked(task, request.user)
            }
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Неверный формат JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["DELETE"])
def api_delete_task(request, task_id):
    """
    API endpoint для удаления задачи.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        task = get_object_or_404(Task, id=task_id)
        task_id_for_websocket = task.id  # Сохраняем ID перед удалением
        task.delete()
        
        # Отправляем WebSocket уведомление об удалении задачи
        try:
            WebSocketService.send_task_deleted(task_id_for_websocket)
        except Exception as e:
            import traceback
            print(f"Failed to send WebSocket notification: {e}")
            print(f"Traceback: {traceback.format_exc()}")
        
        return JsonResponse({
            'success': True,
            'message': 'Задача успешно удалена'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def api_users(request):
    """
    API endpoint для получения списка пользователей (для назначения исполнителей).
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    users = User.objects.all()
    
    return JsonResponse({
        'success': True,
        'users': [
            {
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email
            }
            for user in users
        ]
    })
