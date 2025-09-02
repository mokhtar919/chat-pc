import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

# ضبط إعدادات Django قبل استيراد أي شيء آخر
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chat.settings')
django.setup()

# الآن استورد التطبيقات بعد ضبط الإعدادات
import ch.routing

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            ch.routing.websocket_urlpatterns
        )
    ),
})