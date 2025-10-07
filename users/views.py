from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json

User = get_user_model()


def login_page(request):
    """
    Отображает страницу входа в систему.
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'users/login.html')


def register_page(request):
    """
    Отображает страницу регистрации.
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'users/register.html')


def dashboard(request):
    """
    Главная страница приложения с задачами.
    """
    if not request.user.is_authenticated:
        return redirect('login')
    return render(request, 'tasks/dashboard.html')


@csrf_exempt
@require_http_methods(["POST"])
def api_login(request):
    """
    API endpoint для входа в систему.
    """
    try:
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return JsonResponse({
                'success': False,
                'message': 'Имя пользователя и пароль обязательны'
            }, status=400)
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            return JsonResponse({
                'success': True,
                'message': 'Успешный вход в систему',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name
                }
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Неверное имя пользователя или пароль'
            }, status=401)
            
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
@require_http_methods(["POST"])
def api_register(request):
    """
    API endpoint для регистрации нового пользователя.
    """
    try:
        data = json.loads(request.body)
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        first_name = data.get('first_name', '')
        last_name = data.get('last_name', '')
        
        # Валидация обязательных полей
        if not username or not email or not password:
            return JsonResponse({
                'success': False,
                'message': 'Имя пользователя, email и пароль обязательны'
            }, status=400)
        
        # Проверка длины пароля
        if len(password) < 8:
            return JsonResponse({
                'success': False,
                'message': 'Пароль должен содержать минимум 8 символов'
            }, status=400)
        
        # Проверка существования пользователя
        if User.objects.filter(username=username).exists():
            return JsonResponse({
                'success': False,
                'message': 'Пользователь с таким именем уже существует'
            }, status=400)
        
        if User.objects.filter(email=email).exists():
            return JsonResponse({
                'success': False,
                'message': 'Пользователь с таким email уже существует'
            }, status=400)
        
        # Создание пользователя
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        
        # Автоматический вход после регистрации
        login(request, user)
        
        return JsonResponse({
            'success': True,
            'message': 'Пользователь успешно зарегистрирован',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name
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
@require_http_methods(["POST"])
def api_logout(request):
    """
    API endpoint для выхода из системы.
    """
    try:
        logout(request)
        return JsonResponse({
            'success': True,
            'message': 'Успешный выход из системы'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка сервера: {str(e)}'
        }, status=500)


@require_http_methods(["GET"])
def api_user_info(request):
    """
    API endpoint для получения информации о текущем пользователе.
    """
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'Пользователь не аутентифицирован'
        }, status=401)
    
    return JsonResponse({
        'success': True,
        'user': {
            'id': request.user.id,
            'username': request.user.username,
            'email': request.user.email,
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'is_authenticated': True
        }
    })