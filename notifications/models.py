from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class Notification(models.Model):
    """
    Модель для уведомлений пользователей.
    """
    NOTIFICATION_TYPES = [
        ('task_assigned', 'Задача назначена'),
        ('task_overdue', 'Задача просрочена'),
        ('task_due_soon', 'Задача скоро истекает'),
    ]
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name="Пользователь",
        help_text="Пользователь, которому отправлено уведомление"
    )
    task_id = models.PositiveIntegerField(
        verbose_name="ID задачи",
        help_text="ID задачи, связанной с уведомлением"
    )
    task_title = models.CharField(
        max_length=200,
        verbose_name="Название задачи",
        help_text="Название задачи для отображения"
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        verbose_name="Тип уведомления",
        help_text="Тип уведомления"
    )
    title = models.CharField(
        max_length=200,
        verbose_name="Заголовок",
        help_text="Заголовок уведомления"
    )
    message = models.TextField(
        verbose_name="Сообщение",
        help_text="Текст уведомления"
    )
    is_read = models.BooleanField(
        default=False,
        verbose_name="Прочитано",
        help_text="Отмечено ли уведомление как прочитанное"
    )
    sent_via_telegram = models.BooleanField(
        default=False,
        verbose_name="Отправлено в Telegram",
        help_text="Было ли уведомление отправлено через Telegram"
    )
    sent_via_websocket = models.BooleanField(
        default=False,
        verbose_name="Отправлено через WebSocket",
        help_text="Было ли уведомление отправлено через WebSocket"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
        help_text="Дата и время создания уведомления"
    )
    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Дата прочтения",
        help_text="Дата и время прочтения уведомления"
    )

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f"{self.title} - {self.user.username}"

    def mark_as_read(self):
        """Отметить уведомление как прочитанное."""
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()