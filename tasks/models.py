from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class TaskList(models.Model):
    """Модель списка задач."""
    
    name = models.CharField(
        max_length=200,
        verbose_name='Название',
        help_text='Название списка задач'
    )
    
    description = models.TextField(
        blank=True,

        default='',
        verbose_name='Описание',
        help_text='Описание списка задач'
    )
    
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Владелец',
        help_text='Пользователь, создавший список'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
        help_text='Когда был создан список'
    )
    
    class Meta:
        verbose_name = 'Список задач'
        verbose_name_plural = 'Списки задач'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name


class Task(models.Model):
    """Модель задачи."""
    
    STATUS_CHOICES = [
        ('pending', 'Ожидает'),
        ('in_progress', 'В работе'),
        ('completed', 'Завершена'),
        ('cancelled', 'Отменена'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Низкий'),
        ('medium', 'Средний'),
        ('high', 'Высокий'),
    ]
    
    title = models.CharField(
        max_length=200,
        verbose_name='Заголовок',
        help_text='Название задачи'
    )
    
    description = models.TextField(
        blank=True,
        default='',
        verbose_name='Описание',
        help_text='Подробное описание задачи'
    )
    
    task_list = models.ForeignKey(
        TaskList,
        on_delete=models.CASCADE,
        related_name='tasks',
        verbose_name='Список задач',
        help_text='Список, к которому принадлежит задача'
    )
    
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
        verbose_name='Исполнитель',
        help_text='Пользователь, которому назначена задача'
    )
    
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_tasks',
        verbose_name='Создатель',
        help_text='Пользователь, создавший задачу'
    )
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус',
        help_text='Текущий статус задачи'
    )
    
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='Приоритет',
        help_text='Приоритет выполнения задачи'
    )
    
    due_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Срок выполнения',
        help_text='Дата и время, до которого должна быть выполнена задача'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
        help_text='Когда была создана задача'
    )
    
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата обновления',
        help_text='Когда задача была последний раз изменена'
    )
    
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата завершения',
        help_text='Когда задача была завершена'
    )
    
    class Meta:
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def get_status_display(self):
        """Получить отображаемое название статуса."""
        status_map = {
            'pending': 'Ожидает',
            'in_progress': 'В работе',
            'completed': 'Завершена',
            'cancelled': 'Отменена',
        }
        return status_map.get(self.status, self.status)
    
    def get_priority_display(self):
        """Получить отображаемое название приоритета."""
        priority_map = {
            'low': 'Низкий',
            'medium': 'Средний',
            'high': 'Высокий',
        }
        return priority_map.get(self.priority, self.priority)
    
    def is_overdue(self):
        """Проверить, просрочена ли задача."""
        if not self.due_date:
            return False
        return timezone.now() > self.due_date and self.status not in ['completed', 'cancelled']
    
    def mark_completed(self):
        """Отметить задачу как завершенную."""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])


class TaskTracking(models.Model):
    """
    Модель для отслеживания задач пользователями.
    Позволяет пользователям подписываться на уведомления о конкретных задачах.
    """
    
    TRACKING_TYPES = [
        ('status_change', 'Изменение статуса'),
        ('due_date_change', 'Изменение срока'),
        ('assignment_change', 'Изменение исполнителя'),
        ('all_changes', 'Все изменения'),
    ]
    
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        verbose_name='Пользователь',
        help_text='Пользователь, который отслеживает задачу'
    )
    
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        verbose_name='Задача',
        help_text='Задача, которую отслеживает пользователь'
    )
    
    tracking_type = models.CharField(
        max_length=20,
        choices=TRACKING_TYPES,
        default='all_changes',
        verbose_name='Тип отслеживания',
        help_text='Тип изменений, на которые подписан пользователь'
    )
    
    is_active = models.BooleanField(
        default=True,
        verbose_name='Активно',
        help_text='Активна ли подписка на отслеживание'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
        help_text='Когда была создана подписка'
    )
    
    last_notified_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Последнее уведомление',
        help_text='Когда было отправлено последнее уведомление'
    )
    
    class Meta:
        verbose_name = 'Отслеживание задачи'
        verbose_name_plural = 'Отслеживания задач'
        unique_together = ['user', 'task']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} отслеживает '{self.task.title}'"
    
    def get_tracking_type_display_ru(self):
        """Получить русское название типа отслеживания."""
        type_map = {
            'status_change': 'Изменение статуса',
            'due_date_change': 'Изменение срока',
            'assignment_change': 'Изменение исполнителя',
            'all_changes': 'Все изменения',
        }
        return type_map.get(self.tracking_type, self.tracking_type)
    
    def should_notify(self, change_type):
        """
        Проверить, нужно ли отправлять уведомление для данного типа изменения.
        
        Args:
            change_type: Тип изменения ('status_change', 'due_date_change', 'assignment_change')
            
        Returns:
            bool: True если нужно отправить уведомление
        """
        if not self.is_active:
            return False
            
        if self.tracking_type == 'all_changes':
            return True
            
        return self.tracking_type == change_type
    
    def mark_notified(self):
        """Отметить, что уведомление было отправлено."""
        self.last_notified_at = timezone.now()
        self.save(update_fields=['last_notified_at'])
    
    @classmethod
    def get_trackers_for_task(cls, task, change_type=None):
        """
        Получить всех пользователей, отслеживающих данную задачу.
        
        Args:
            task: Задача
            change_type: Тип изменения (опционально)
            
        Returns:
            QuerySet: Пользователи, отслеживающие задачу
        """
        trackers = cls.objects.filter(
            task=task,
            is_active=True
        )
        
        if change_type:
            trackers = trackers.filter(
                models.Q(tracking_type='all_changes') | 
                models.Q(tracking_type=change_type)
            )
        
        return trackers.select_related('user')
    
    @classmethod
    def get_tracked_tasks_for_user(cls, user):
        """
        Получить все задачи, отслеживаемые пользователем.
        
        Args:
            user: Пользователь
            
        Returns:
            QuerySet: Отслеживаемые задачи
        """
        return cls.objects.filter(
            user=user,
            is_active=True
        ).select_related('task', 'task__task_list', 'task__assigned_to')