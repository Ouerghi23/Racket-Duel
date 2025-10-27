import json
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import User
from .models import GameSession, Player

class GameConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.session_id = self.scope['url_route']['kwargs']['session_id']
        self.group_name = f"game_{self.session_id}"

        # Rejoindre le groupe du jeu
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        await self.accept()

        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "player_join",
                "message": f"Nouveau joueur connecté à la session {self.session_id}"
            }
        )

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)

        # Diffuser les positions, coups, score...
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "game_event",
                "event": data["event"],
                "payload": data["payload"],
            }
        )

    async def game_event(self, event):
        await self.send(text_data=json.dumps({
            "event": event["event"],
            "payload": event["payload"]
        }))

    async def player_join(self, event):
        await self.send(text_data=json.dumps({
            "event": "player_join",
            "message": event["message"]
        }))
