from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from .notification_service import NotificationService
from .models import Notification
import json


@csrf_exempt
@require_http_methods(["GET"])
def api_notifications(request):
    """
    API endpoint для получения уведомлений пользователя.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        unread_only = request.GET.get('unread_only', 'false').lower() == 'true'
        
        if unread_only:
            notifications = Notification.objects.filter(
                user=request.user,
                is_read=False
            ).order_by('-created_at')
        else:
            notifications = Notification.objects.filter(
                user=request.user
            ).order_by('-created_at')
        
        notifications_data = []
        for notification in notifications:
            notifications_data.append({
                'id': notification.id,
                'title': notification.title,
                'message': notification.message,
                'notification_type': notification.notification_type,
                'task_id': notification.task_id,
                'task_title': notification.task_title,
                'is_read': notification.is_read,
                'sent_via_telegram': notification.sent_via_telegram,
                'sent_via_websocket': notification.sent_via_websocket,
                'created_at': notification.created_at.isoformat(),
                'read_at': notification.read_at.isoformat() if notification.read_at else None,
            })
        
        return JsonResponse({
            'success': True,
            'notifications': notifications_data,
            'count': len(notifications_data)
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка при получении уведомлений: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def api_mark_notification_read(request, notification_id):
    """
    API endpoint для отметки уведомления как прочитанного.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        notification = Notification.objects.get(
            id=notification_id,
            user=request.user
        )
        
        if not notification.is_read:
            notification.mark_as_read()
            success = True
        else:
            success = True  # Уже прочитано
        
        if success:
            return JsonResponse({
                'success': True,
                'message': 'Уведомление отмечено как прочитанное'
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Уведомление не найдено'
            }, status=404)
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка при обновлении уведомления: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def api_mark_all_notifications_read(request):
    """
    API endpoint для отметки всех уведомлений как прочитанных.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(is_read=True)
        
        return JsonResponse({
            'success': True,
            'message': f'Отмечено как прочитанные: {count} уведомлений',
            'count': count
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка при обновлении уведомлений: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def api_notification_stats(request):
    """
    API endpoint для получения статистики уведомлений.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    try:
        from .models import Notification
        
        total_notifications = Notification.objects.filter(user=request.user).count()
        unread_notifications = Notification.objects.filter(
            user=request.user, 
            is_read=False
        ).count()
        
        # Статистика по типам
        type_stats = {}
        for notification_type, _ in Notification.NOTIFICATION_TYPES:
            count = Notification.objects.filter(
                user=request.user,
                notification_type=notification_type
            ).count()
            type_stats[notification_type] = count
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total': total_notifications,
                'unread': unread_notifications,
                'read': total_notifications - unread_notifications,
                'by_type': type_stats
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка при получении статистики: {str(e)}'
        }, status=500)
