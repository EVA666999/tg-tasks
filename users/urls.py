from django.urls import path
from . import views

urlpatterns = [
    # Страницы аутентификации
    path('', views.login_page, name='login'),
    path('login/', views.login_page, name='login'),
    path('register/', views.register_page, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # API для аутентификации
    path('api/auth/login/', views.api_login, name='api_login'),
    path('api/auth/register/', views.api_register, name='api_register'),
    path('api/auth/logout/', views.api_logout, name='api_logout'),
    path('api/auth/user/', views.api_user_info, name='api_user_info'),
]
