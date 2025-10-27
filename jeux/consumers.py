
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from .models import Player, GameSession, Score

class PingPongConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.session_id = self.scope['url_route']['kwargs']['session_id']
        self.room_group_name = f'game_{self.session_id}'
        self.user = self.scope['user']
        
        # Rejoindre le groupe
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Récupérer les infos du joueur
        if self.user.is_authenticated:
            player_info = await self.get_player_info()
            
            # Envoyer les infos au client
            await self.send(text_data=json.dumps({
                'event': 'player_join',
                'payload': {
                    'username': player_info['username'],
                    'avatar': player_info['avatar'],
                    'score': player_info['score']
                }
            }))
            
            # Notifier les autres
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'player_joined',
                    'username': player_info['username'],
                    'avatar': player_info['avatar']
                }
            )

    async def disconnect(self, close_code):
        # Quitter le groupe
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        
        # Notifier les autres
        if self.user.is_authenticated:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'player_left',
                    'username': self.user.username
                }
            )

    async def receive(self, text_data):
        data = json.loads(text_data)
        event = data.get('event')
        payload = data.get('payload', {})
        
        # Retransmettre à tous les clients du groupe
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'game_message',
                'event': event,
                'payload': payload,
                'sender': self.user.username if self.user.is_authenticated else 'anonymous'
            }
        )
        
        # Enregistrer les scores si nécessaire
        if event == 'score':
            await self.save_score(payload)

    async def game_message(self, event):
        # Envoyer le message au WebSocket
        await self.send(text_data=json.dumps({
            'event': event['event'],
            'payload': event['payload']
        }))

    async def player_joined(self, event):
        await self.send(text_data=json.dumps({
            'event': 'player_join',
            'payload': {
                'username': event['username'],
                'avatar': event['avatar']
            }
        }))

    async def player_left(self, event):
        await self.send(text_data=json.dumps({
            'event': 'player_left',
            'payload': {
                'username': event['username']
            }
        }))

    @database_sync_to_async
    def get_player_info(self):
        try:
            player = Player.objects.get(user=self.user)
            return {
                'username': self.user.username,
                'avatar': player.avatar,
                'score': player.total_score
            }
        except Player.DoesNotExist:
            # Créer le joueur s'il n'existe pas
            player = Player.objects.create(user=self.user)
            return {
                'username': self.user.username,
                'avatar': '👤',
                'score': 0
            }

    @database_sync_to_async
    def save_score(self, scores):
        try:
            session = GameSession.objects.get(session_id=self.session_id)
            player = Player.objects.get(user=self.user)
            
            # Enregistrer le score
            score_value = scores.get('player1', 0) if player in session.players.all() else scores.get('player2', 0)
            
            Score.objects.update_or_create(
                player=player,
                session=session,
                defaults={'points': score_value}
            )
            
            # Mettre à jour le total
            player.total_score += score_value
            player.save()
        except Exception as e:
            print(f"Erreur sauvegarde score: {e}")