# ============= jeux/urls.py =============
"""
URLs pour l'application de jeu Ping Pong
"""

from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Page d'accueil
    path('', views.home, name='home'),
    
    # Authentification
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='jeux/login.html'), name='login'),
    path('logout/', views.user_logout, name='logout'),
    
    # Lobby et sessions
    path('lobby/', views.game_lobby, name='game_lobby'),
    path('session/create/', views.create_session, name='create_session'),
    path('session/join/<str:session_id>/', views.join_session, name='join_session'),
    path('session/leave/<str:session_id>/', views.leave_session, name='leave_session'),
    path('session/status/<str:session_id>/', views.session_status, name='session_status'),
    
    # Jeu
    path('play/<str:session_id>/', views.play_game, name='play_game'),
    path('pingpong/<str:session_id>/', views.pingpong_neon, name='pingpong_neon'),  # Alias
    
    # Profil et historique
    path('history/', views.game_history, name='game_history'),
    path('profile/', views.player_profile, name='player_profile'),
    path('profile/<str:username>/', views.player_profile, name='player_profile_user'),
]