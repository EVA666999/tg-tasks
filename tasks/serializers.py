from rest_framework import serializers
from django.contrib.auth import get_user_model
from tasks.models import TaskList, Task, TaskTracking
from notifications.models import Notification

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Сериализатор для пользователей."""
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class TaskListSerializer(serializers.ModelSerializer):
    """Сериализатор для списков задач."""
    
    class Meta:
        model = TaskList
        fields = ['id', 'name', 'description', 'created_at']
        read_only_fields = ['id', 'created_at']


class TaskSerializer(serializers.ModelSerializer):
    """Сериализатор для задач."""
    assigned_to = UserSerializer(read_only=True)
    assigned_to_id = serializers.IntegerField(write_only=True, required=False)
    task_list = TaskListSerializer(read_only=True)
    task_list_id = serializers.IntegerField(write_only=True)
    created_by = UserSerializer(read_only=True)
    is_tracked = serializers.SerializerMethodField()
    trackers_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Task
        fields = [
            'id', 'title', 'description', 'priority', 'status',
            'due_date', 'created_at', 'updated_at', 'completed_at',
            'assigned_to', 'assigned_to_id', 'task_list', 'task_list_id',
            'created_by', 'is_tracked', 'trackers_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'completed_at', 'created_by']
    
    def get_is_tracked(self, obj):
        """Проверить, отслеживает ли текущий пользователь эту задачу."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return TaskTracking.objects.filter(
                user=request.user,
                task=obj,
                is_active=True
            ).exists()
        return False
    
    def get_trackers_count(self, obj):
        """Получить количество пользователей, отслеживающих задачу."""
        return TaskTracking.objects.filter(task=obj, is_active=True).count()
    
    def create(self, validated_data):
        """Создание задачи с автоматическим назначением создателя."""
        assigned_to_id = validated_data.pop('assigned_to_id', None)
        task_list_id = validated_data.pop('task_list_id')
        
        # Получаем объекты
        task_list = TaskList.objects.get(id=task_list_id)
        assigned_to = None
        if assigned_to_id:
            assigned_to = User.objects.get(id=assigned_to_id)
        
        # Создаем задачу
        task = Task.objects.create(
            task_list=task_list,
            assigned_to=assigned_to,
            created_by=self.context['request'].user,
            **validated_data
        )
        
        return task


class NotificationSerializer(serializers.ModelSerializer):
    """Сериализатор для уведомлений."""
    
    class Meta:
        model = Notification
        fields = [
            'id', 'title', 'message', 'notification_type',
            'task_id', 'task_title', 'is_read', 'sent_via_telegram',
            'created_at', 'read_at'
        ]
        read_only_fields = ['id', 'created_at', 'read_at']


class TaskTrackingSerializer(serializers.ModelSerializer):
    """Сериализатор для отслеживания задач."""
    user = UserSerializer(read_only=True)
    task = TaskSerializer(read_only=True)
    tracking_type_display = serializers.SerializerMethodField()
    
    class Meta:
        model = TaskTracking
        fields = [
            'id', 'user', 'task', 'tracking_type', 'tracking_type_display',
            'is_active', 'created_at', 'last_notified_at'
        ]
    
    def get_tracking_type_display(self, obj):
        return obj.get_tracking_type_display_ru()


class CreateTaskTrackingSerializer(serializers.ModelSerializer):
    """Сериализатор для создания отслеживания задачи."""
    
    class Meta:
        model = TaskTracking
        fields = ['task', 'tracking_type']
    
    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)
    
    def validate_task(self, task):
        """Проверяем, что пользователь может отслеживать эту задачу."""
        # Теперь любой пользователь может отслеживать любые задачи
        # (можно добавить более сложную логику прав при необходимости)
        return task


class TelegramAuthSerializer(serializers.Serializer):
    """Сериализатор для аутентификации через Telegram."""
    telegram_id = serializers.IntegerField()
    username = serializers.CharField(max_length=200, required=False)
    first_name = serializers.CharField(max_length=200, required=False)
    last_name = serializers.CharField(max_length=200, required=False)
