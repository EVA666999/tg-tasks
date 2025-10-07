"""
Сервис для отслеживания онлайн статуса пользователей.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from typing import Set, List
import json
import redis
import os

User = get_user_model()


class OnlineUserService:
    """Сервис для управления онлайн статусом пользователей."""
    
    ONLINE_USERS_CACHE_KEY = "online_users"
    CACHE_TIMEOUT = 60  # 1 минута (быстрее очистка)
    
    @classmethod
    def _get_redis_client(cls):
        """Получить клиент Redis."""
        try:
            redis_url = os.getenv('REDIS_URL', 'redis://redis:6379/0')
            return redis.from_url(redis_url, decode_responses=True)
        except Exception:
            # Fallback to cache if Redis is not available
            return None
    
    @classmethod
    def add_online_user(cls, user_id: int) -> None:
        """Добавить пользователя в список онлайн."""
        redis_client = cls._get_redis_client()
        if redis_client:
            try:
                redis_client.sadd(cls.ONLINE_USERS_CACHE_KEY, str(user_id))
                redis_client.expire(cls.ONLINE_USERS_CACHE_KEY, cls.CACHE_TIMEOUT)
            except Exception:
                # Fallback to cache
                online_users = cls.get_online_users()
                online_users.add(user_id)
                cls._save_online_users(online_users)
        else:
            online_users = cls.get_online_users()
            online_users.add(user_id)
            cls._save_online_users(online_users)
    
    @classmethod
    def remove_online_user(cls, user_id: int) -> None:
        """Удалить пользователя из списка онлайн."""
        redis_client = cls._get_redis_client()
        if redis_client:
            try:
                redis_client.srem(cls.ONLINE_USERS_CACHE_KEY, str(user_id))
            except Exception:
                # Fallback to cache
                online_users = cls.get_online_users()
                online_users.discard(user_id)
                cls._save_online_users(online_users)
        else:
            online_users = cls.get_online_users()
            online_users.discard(user_id)
            cls._save_online_users(online_users)
    
    @classmethod
    def is_user_online(cls, user_id: int) -> bool:
        """Проверить, онлайн ли пользователь."""
        redis_client = cls._get_redis_client()
        if redis_client:
            try:
                return redis_client.sismember(cls.ONLINE_USERS_CACHE_KEY, str(user_id))
            except Exception:
                # Fallback to cache
                online_users = cls.get_online_users()
                return user_id in online_users
        else:
            online_users = cls.get_online_users()
            return user_id in online_users
    
    @classmethod
    def get_online_users(cls) -> Set[int]:
        """Получить множество ID онлайн пользователей."""
        redis_client = cls._get_redis_client()
        if redis_client:
            try:
                members = redis_client.smembers(cls.ONLINE_USERS_CACHE_KEY)
                return {int(user_id) for user_id in members}
            except Exception:
                # Fallback to cache
                cached_users = cache.get(cls.ONLINE_USERS_CACHE_KEY, set())
                if isinstance(cached_users, str):
                    try:
                        cached_users = set(json.loads(cached_users))
                    except (json.JSONDecodeError, TypeError):
                        cached_users = set()
                return cached_users
        else:
            cached_users = cache.get(cls.ONLINE_USERS_CACHE_KEY, set())
            if isinstance(cached_users, str):
                try:
                    cached_users = set(json.loads(cached_users))
                except (json.JSONDecodeError, TypeError):
                    cached_users = set()
            return cached_users
    
    @classmethod
    def get_online_users_count(cls) -> int:
        """Получить количество онлайн пользователей."""
        return len(cls.get_online_users())
    
    @classmethod
    def get_online_users_list(cls) -> List[dict]:
        """Получить список онлайн пользователей с их данными."""
        online_user_ids = cls.get_online_users()
        if not online_user_ids:
            return []
        
        users = User.objects.filter(id__in=online_user_ids).values(
            'id', 'username', 'first_name', 'last_name', 'email'
        )
        return list(users)
    
    @classmethod
    def _save_online_users(cls, online_users: Set[int]) -> None:
        """Сохранить список онлайн пользователей в кеш."""
        cache.set(
            cls.ONLINE_USERS_CACHE_KEY, 
            json.dumps(list(online_users)), 
            cls.CACHE_TIMEOUT
        )
    
    @classmethod
    def cleanup_expired_users(cls) -> None:
        """Очистить истекших пользователей (вызывается периодически)."""
        # В реальном приложении здесь можно добавить логику
        # для удаления пользователей, которые не активны долгое время
        pass
