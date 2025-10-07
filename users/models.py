from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """
    Кастомная модель пользователя, расширяющая стандартную модель Django.
    """

    email = models.EmailField(
        unique=True,
        verbose_name="Email",
        help_text="Уникальный email адрес пользователя"
    )
    username = models.CharField(
        max_length=200,
        unique=True,
        verbose_name="Имя пользователя",
        help_text="Имя пользователя"
    )
    first_name = models.CharField(
        max_length=200,
        verbose_name="Имя",
        help_text="Имя пользователя"
    )
    last_name = models.CharField(
        max_length=200,
        verbose_name="Фамилия",
        help_text="Фамилия пользователя"
    )
    password = models.CharField(
        max_length=200,
        verbose_name="Пароль",
        help_text="Пароль пользователя"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
        help_text="Дата регистрации пользователя"
    )

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ['-created_at']

    def __str__(self) -> str:
        return self.username