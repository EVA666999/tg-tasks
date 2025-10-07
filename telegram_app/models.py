from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class TelegramUser(models.Model):
    """
    Модель для связи пользователей Django с Telegram.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='telegram_profile',
        verbose_name="Пользователь Django"
    )
    telegram_id = models.BigIntegerField(
        unique=True,
        verbose_name="Telegram ID",
        help_text="Уникальный ID пользователя в Telegram"
    )
    telegram_username = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name="Telegram Username",
        help_text="Имя пользователя в Telegram (@username)"
    )
    first_name = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name="Имя в Telegram",
        help_text="Имя пользователя в Telegram"
    )
    last_name = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name="Фамилия в Telegram",
        help_text="Фамилия пользователя в Telegram"
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Активен",
        help_text="Активен ли пользователь в боте"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
        help_text="Дата регистрации в боте"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Дата обновления",
        help_text="Дата последнего обновления"
    )

    class Meta:
        verbose_name = "Telegram пользователь"
        verbose_name_plural = "Telegram пользователи"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} (@{self.telegram_username})"
