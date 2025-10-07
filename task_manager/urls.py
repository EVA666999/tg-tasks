"""
URL configuration for task_manager project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import path, include
from django.http import HttpResponse
from django.contrib import admin

def websocket_test(request):
    """Простая страница для тестирования WebSocket"""
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>WebSocket Test</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            .container { max-width: 800px; margin: 0 auto; }
            .log { background: #f5f5f5; padding: 10px; margin: 10px 0; border-radius: 5px; }
            .status { padding: 5px 10px; border-radius: 3px; margin: 5px 0; }
            .connected { background: #d4edda; color: #155724; }
            .disconnected { background: #f8d7da; color: #721c24; }
            button { padding: 10px 20px; margin: 5px; background: #007bff; color: white; border: none; border-radius: 3px; cursor: pointer; }
            button:hover { background: #0056b3; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔌 WebSocket Test Page</h1>
            
            <div id="status" class="status disconnected">❌ Disconnected</div>
            
            <div>
                <button onclick="connectTasks()">Connect to Tasks</button>
                <button onclick="connectNotifications()">Connect to Notifications</button>
                <button onclick="disconnect()">Disconnect</button>
                <button onclick="sendPing()">Send Ping</button>
                <button onclick="clearLog()">Clear Log</button>
            </div>
            
            <h3>📨 Messages:</h3>
            <div id="messages" class="log"></div>
        </div>

        <script>
            let socket = null;
            const statusEl = document.getElementById('status');
            const messagesEl = document.getElementById('messages');

            function updateStatus(message, isConnected) {
                statusEl.textContent = message;
                statusEl.className = 'status ' + (isConnected ? 'connected' : 'disconnected');
            }

            function addMessage(message) {
                const time = new Date().toLocaleTimeString();
                messagesEl.innerHTML += `<div><strong>[${time}]</strong> ${message}</div>`;
                messagesEl.scrollTop = messagesEl.scrollHeight;
            }

            function connectTasks() {
                if (socket) socket.close();
                
                socket = new WebSocket('ws://127.0.0.1:8000/ws/tasks/');
                
                socket.onopen = function() {
                    updateStatus('✅ Connected to Tasks WebSocket', true);
                    addMessage('Connected to Tasks WebSocket');
                };
                
                socket.onmessage = function(event) {
                    const data = JSON.parse(event.data);
                    addMessage(`📨 Received: ${JSON.stringify(data, null, 2)}`);
                };
                
                socket.onclose = function() {
                    updateStatus('❌ Disconnected', false);
                    addMessage('WebSocket connection closed');
                };
                
                socket.onerror = function(error) {
                    updateStatus('❌ Error', false);
                    addMessage(`Error: ${error}`);
                };
            }

            function connectNotifications() {
                if (socket) socket.close();
                
                socket = new WebSocket('ws://127.0.0.1:8000/ws/notifications/');
                
                socket.onopen = function() {
                    updateStatus('✅ Connected to Notifications WebSocket', true);
                    addMessage('Connected to Notifications WebSocket');
                };
                
                socket.onmessage = function(event) {
                    const data = JSON.parse(event.data);
                    addMessage(`📨 Received: ${JSON.stringify(data, null, 2)}`);
                };
                
                socket.onclose = function() {
                    updateStatus('❌ Disconnected', false);
                    addMessage('WebSocket connection closed');
                };
                
                socket.onerror = function(error) {
                    updateStatus('❌ Error', false);
                    addMessage(`Error: ${error}`);
                };
            }

            function disconnect() {
                if (socket) {
                    socket.close();
                    socket = null;
                }
            }

            function sendPing() {
                if (socket && socket.readyState === WebSocket.OPEN) {
                    socket.send(JSON.stringify({type: 'ping'}));
                    addMessage('📤 Sent ping');
                } else {
                    addMessage('❌ Not connected');
                }
            }

            function clearLog() {
                messagesEl.innerHTML = '';
            }

            // Auto-connect to tasks on page load
            window.onload = function() {
                connectTasks();
            };
        </script>
    </body>
    </html>
    """
    return HttpResponse(html)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("users.urls")),
    path("tasks/", include("tasks.urls")),
    path("notifications/", include("notifications.urls")),
    path("api/", include("tasks.drf_urls")),  # Включаем DRF API для отслеживания задач
    path("ws-test/", websocket_test, name="websocket_test"),  # Тестовая страница WebSocket
]
