from django.urls import path

from .consumers import SensorLiveConsumer

websocket_urlpatterns = [
    path("ws/monitoring/sensor/<int:pk>/", SensorLiveConsumer.as_asgi()),
]
