
import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator

# IMPORTANT: Mettre le nom de TON projet
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'game.settings')

# Initialiser Django avant d'importer les routes
django_asgi_app = get_asgi_application()

# IMPORTANT: Importer APRÈS get_asgi_application()
from jeux import routing

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AllowedHostsOriginValidator(
        AuthMiddlewareStack(
            URLRouter(
                routing.websocket_urlpatterns
            )
        )
    ),
})