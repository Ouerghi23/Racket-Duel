# ============= jeux/views.py - COMPLET =============
"""
Toutes les vues pour le jeu Ping Pong
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from .models import Player, GameSession, Score
import uuid


# ===========================
# PAGE D'ACCUEIL
# ===========================

def home(request):
    """Page d'accueil avec classement"""
    leaderboard = Player.objects.filter(is_blocked=False).order_by('-total_score')[:10]
    active_sessions = GameSession.objects.filter(status__in=['waiting', 'playing']).count()
    total_players = Player.objects.filter(is_blocked=False).count()
    recent_games = GameSession.objects.filter(status='finished').order_by('-finished_at')[:5]
    
    context = {
        'leaderboard': leaderboard,
        'active_sessions': active_sessions,
        'total_players': total_players,
        'recent_games': recent_games,
    }
    return render(request, 'jeux/home.html', context)


# ===========================
# INSCRIPTION / CONNEXION
# ===========================

def register(request):
    """Inscription d'un nouveau joueur"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Le Player est créé automatiquement via le signal dans models.py
            login(request, user)
            return redirect('game_lobby')
    else:
        form = UserCreationForm()
    return render(request, 'jeux/register.html', {'form': form})


def user_logout(request):
    """Déconnexion"""
    logout(request)
    return redirect('home')


# ===========================
# LOBBY DU JEU
# ===========================

@login_required
def game_lobby(request):
    """Lobby du jeu - Liste des sessions disponibles"""
    player = request.user.player
    
    # Vérifier si le joueur est bloqué
    if player.is_blocked:
        return render(request, 'jeux/blocked.html', {
            'reason': player.blocked_reason or 'Votre compte a été bloqué.'
        })
    
    # Récupérer les sessions en attente
    waiting_sessions = GameSession.objects.filter(status='waiting').prefetch_related('players')
    # Récupérer les sessions en cours
    playing_sessions = GameSession.objects.filter(status='playing').prefetch_related('players')
    
    # Mes sessions actives
    my_sessions = GameSession.objects.filter(
        players=player,
        status__in=['waiting', 'playing']
    ).order_by('-created_at')
    
    context = {
        'player': player,
        'waiting_sessions': waiting_sessions,
        'playing_sessions': playing_sessions,
        'my_sessions': my_sessions,
    }
    return render(request, 'jeux/lobby.html', context)


# ===========================
# CRÉER UNE SESSION
# ===========================

@login_required
def create_session(request):
    """Créer une nouvelle session de jeu"""
    player = request.user.player
    
    if player.is_blocked:
        return redirect('game_lobby')
    
    # Créer la session
    session = GameSession.objects.create(
        session_id=str(uuid.uuid4())[:8].upper(),
        status='waiting',
        max_players=2  # Ping Pong = 2 joueurs max
    )
    session.players.add(player)
    
    # Mettre à jour la dernière activité
    player.update_last_active()
    
    # Rediriger vers la page du jeu
    return redirect('play_game', session_id=session.session_id)


# ===========================
# REJOINDRE UNE SESSION
# ===========================

@login_required
def join_session(request, session_id):
    """Rejoindre une session existante"""
    player = request.user.player
    session = get_object_or_404(GameSession, session_id=session_id)
    
    if player.is_blocked:
        return redirect('game_lobby')
    
    # Vérifier si la session n'est pas pleine
    if session.players.count() < session.max_players:
        session.players.add(player)
        
        # Si on a 2 joueurs, démarrer la partie
        if session.players.count() == 2 and session.status == 'waiting':
            session.start_game()
        
        player.update_last_active()
        return redirect('play_game', session_id=session.session_id)
    else:
        # Session pleine
        return redirect('game_lobby')


# ===========================
# PAGE DU JEU (PING PONG)
# ===========================

@login_required
def play_game(request, session_id):
    """Page du jeu Ping Pong"""
    player = request.user.player
    session = get_object_or_404(GameSession, session_id=session_id)
    
    # Vérifier si bloqué
    if player.is_blocked:
        return render(request, 'jeux/blocked.html', {
            'reason': player.blocked_reason
        })
    
    # Ajouter le joueur à la session s'il n'y est pas déjà
    if player not in session.players.all():
        if session.players.count() < session.max_players:
            session.players.add(player)
        else:
            # Session pleine, rediriger vers le lobby
            return redirect('game_lobby')
    
    # Démarrer la partie si on a 2 joueurs
    if session.players.count() == 2 and session.status == 'waiting':
        session.start_game()
    
    # Mettre à jour la dernière activité
    player.update_last_active()
    
    # Récupérer les joueurs de la session
    players_list = list(session.players.all())
    
    context = {
        'session': session,
        'session_id': session.session_id,
        'player': player,
        'players': players_list,
        'player_count': len(players_list),
    }
    
    return render(request, 'jeux/pingpong_neon.html', context)


# ===========================
# ALIAS (pour compatibilité avec ton URL)
# ===========================

@login_required
def pingpong_neon(request, session_id):
    """Alias pour play_game - pour compatibilité avec tes URLs"""
    return play_game(request, session_id)


# ===========================
# QUITTER UNE SESSION
# ===========================

@login_required
def leave_session(request, session_id):
    """Quitter une session de jeu"""
    player = request.user.player
    session = get_object_or_404(GameSession, session_id=session_id)
    
    # Retirer le joueur de la session
    session.players.remove(player)
    
    # Si plus personne, annuler la session
    if session.players.count() == 0:
        session.cancel_game()
    
    return redirect('game_lobby')


# ===========================
# API - Statut de la session (optionnel)
# ===========================

@login_required
def session_status(request, session_id):
    """API pour récupérer le statut d'une session (JSON)"""
    session = get_object_or_404(GameSession, session_id=session_id)
    
    data = {
        'session_id': session.session_id,
        'status': session.status,
        'player_count': session.players.count(),
        'max_players': session.max_players,
        'players': [
            {
                'username': p.user.username,
                'avatar': p.avatar,
                'score': p.total_score
            }
            for p in session.players.all()
        ]
    }
    
    return JsonResponse(data)


# ===========================
# HISTORIQUE DES PARTIES
# ===========================

@login_required
def game_history(request):
    """Historique des parties du joueur"""
    player = request.user.player
    
    # Toutes les sessions où le joueur a participé
    sessions = GameSession.objects.filter(
        players=player
    ).order_by('-finished_at')
    
    # Tous les scores du joueur
    scores = Score.objects.filter(
        player=player
    ).select_related('session').order_by('-recorded_at')
    
    context = {
        'player': player,
        'sessions': sessions,
        'scores': scores,
    }
    
    return render(request, 'jeux/history.html', context)


# ===========================
# PROFIL JOUEUR
# ===========================

@login_required
def player_profile(request, username=None):
    """Profil d'un joueur"""
    if username:
        # Voir le profil d'un autre joueur
        from django.contrib.auth.models import User
        user = get_object_or_404(User, username=username)
        player = user.player
    else:
        # Voir son propre profil
        player = request.user.player
    
    # Statistiques
    total_games = player.games_played
    total_wins = player.games_won
    win_rate = player.win_rate
    
    # Dernières parties
    recent_sessions = GameSession.objects.filter(
        players=player,
        status='finished'
    ).order_by('-finished_at')[:10]
    
    context = {
        'profile_player': player,
        'total_games': total_games,
        'total_wins': total_wins,
        'win_rate': win_rate,
        'recent_sessions': recent_sessions,
    }
    
    return render(request, 'jeux/profile.html', context)