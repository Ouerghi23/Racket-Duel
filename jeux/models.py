# ============= jeux/models.py =============
"""
Modèles pour le jeu multi-joueurs
4 modèles principaux: Player, GameSession, Score, ActionLog
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models.signals import post_save
from django.dispatch import receiver


# ===========================
# MODÈLE JOUEUR
# ===========================

class Player(models.Model):
    """
    Profil joueur étendu lié au User Django
    Contient les statistiques et le statut de blocage
    """
    
    # Relation One-to-One avec User
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='player',
        verbose_name='Utilisateur'
    )
    
    # Informations du joueur
    avatar = models.CharField(
        max_length=100,
        default='👤',
        verbose_name='Avatar'
    )
    
    # Statistiques
    total_score = models.IntegerField(
        default=0,
        verbose_name='Score total'
    )
    
    games_played = models.IntegerField(
        default=0,
        verbose_name='Parties jouées'
    )
    
    games_won = models.IntegerField(
        default=0,
        verbose_name='Parties gagnées'
    )
    
    # Statut de blocage
    is_blocked = models.BooleanField(
        default=False,
        verbose_name='Joueur bloqué'
    )
    
    blocked_reason = models.TextField(
        blank=True,
        null=True,
        verbose_name='Raison du blocage'
    )
    
    # Dates
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Créé le'
    )
    
    last_active = models.DateTimeField(
        default=timezone.now,
        verbose_name='Dernière activité'
    )
    
    class Meta:
        verbose_name = "Joueur"
        verbose_name_plural = "Joueurs"
        ordering = ['-total_score']  # Tri par score décroissant
    
    def __str__(self):
        return f"{self.user.username} - Score: {self.total_score}"
    
    @property
    def win_rate(self):
        """Calcule le taux de victoire en pourcentage"""
        if self.games_played == 0:
            return 0
        return round((self.games_won / self.games_played) * 100, 2)
    
    def update_last_active(self):
        """Met à jour la dernière activité"""
        self.last_active = timezone.now()
        self.save(update_fields=['last_active'])


# Signal pour créer automatiquement un Player quand un User est créé
@receiver(post_save, sender=User)
def create_player_profile(sender, instance, created, **kwargs):
    """Crée automatiquement un profil Player pour chaque nouveau User"""
    if created:
        Player.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_player_profile(sender, instance, **kwargs):
    """Sauvegarde le profil Player quand le User est sauvegardé"""
    if hasattr(instance, 'player'):
        instance.player.save()


# ===========================
# MODÈLE SESSION DE JEU
# ===========================

class GameSession(models.Model):
    """
    Session de jeu multi-joueurs
    Une session peut avoir plusieurs joueurs et un gagnant
    """
    
    STATUS_CHOICES = [
        ('waiting', 'En attente'),
        ('playing', 'En cours'),
        ('finished', 'Terminée'),
        ('cancelled', 'Annulée'),
    ]
    
    # Identifiant unique de la session
    session_id = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='ID Session'
    )
    
    # Joueurs participants (relation Many-to-Many)
    players = models.ManyToManyField(
        Player,
        related_name='sessions',
        verbose_name='Joueurs'
    )
    
    # Statut de la session
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='waiting',
        verbose_name='Statut'
    )
    
    # Gagnant de la session
    winner = models.ForeignKey(
        Player,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='won_sessions',
        verbose_name='Gagnant'
    )
    
    # Configuration
    max_players = models.IntegerField(
        default=4,
        verbose_name='Nombre max de joueurs'
    )
    
    # Dates
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Créée le'
    )
    
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Démarrée le'
    )
    
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Terminée le'
    )
    
    class Meta:
        verbose_name = "Session de jeu"
        verbose_name_plural = "Sessions de jeu"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Session {self.session_id} - {self.get_status_display()}"
    
    @property
    def duration(self):
        """Calcule la durée de la session"""
        if self.started_at and self.finished_at:
            delta = self.finished_at - self.started_at
            minutes = delta.seconds // 60
            seconds = delta.seconds % 60
            return f"{minutes}min {seconds}s"
        return "N/A"
    
    @property
    def is_full(self):
        """Vérifie si la session est pleine"""
        return self.players.count() >= self.max_players
    
    def start_game(self):
        """Démarre la partie"""
        if self.status == 'waiting':
            self.status = 'playing'
            self.started_at = timezone.now()
            self.save()
            return True
        return False
    
    def finish_game(self, winner=None):
        """Termine la partie"""
        if self.status == 'playing':
            self.status = 'finished'
            self.finished_at = timezone.now()
            if winner:
                self.winner = winner
            self.save()
            return True
        return False
    
    def cancel_game(self):
        """Annule la partie"""
        if self.status in ['waiting', 'playing']:
            self.status = 'cancelled'
            self.finished_at = timezone.now()
            self.save()
            return True
        return False


# ===========================
# MODÈLE SCORE
# ===========================

class Score(models.Model):
    """
    Score d'un joueur dans une session
    Unique pour chaque couple (joueur, session)
    """
    
    # Relations
    player = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='scores',
        verbose_name='Joueur'
    )
    
    session = models.ForeignKey(
        GameSession,
        on_delete=models.CASCADE,
        related_name='scores',
        verbose_name='Session'
    )
    
    # Score
    points = models.IntegerField(
        default=0,
        verbose_name='Points'
    )
    
    rank = models.IntegerField(
        default=0,
        verbose_name='Rang'
    )
    
    # Date
    recorded_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Enregistré le'
    )
    
    class Meta:
        verbose_name = "Score"
        verbose_name_plural = "Scores"
        ordering = ['-points']
        unique_together = ['player', 'session']  # Un seul score par joueur par session
    
    def __str__(self):
        return f"{self.player.user.username} - {self.points} pts (Session {self.session.session_id})"
    
    def save(self, *args, **kwargs):
        """Override save pour mettre à jour les stats du joueur"""
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        if is_new:
            # Mettre à jour le score total du joueur
            self.player.total_score += self.points
            self.player.games_played += 1
            
            # Si c'est le premier rang, c'est une victoire
            if self.rank == 1:
                self.player.games_won += 1
            
            self.player.save()


# ===========================
# MODÈLE JOURNAL DES ACTIONS
# ===========================

class ActionLog(models.Model):
    """
    Journal des actions administratives
    Pour la traçabilité et l'audit
    """
    
    ACTION_CHOICES = [
        ('block', 'Blocage'),
        ('unblock', 'Déblocage'),
        ('delete', 'Suppression'),
        ('score_reset', 'Reset score'),
        ('warning', 'Avertissement'),
    ]
    
    # Admin qui a effectué l'action
    admin = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='admin_actions',
        verbose_name='Administrateur'
    )
    
    # Joueur ciblé (peut être null si supprimé)
    target_player = models.ForeignKey(
        Player,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Joueur ciblé'
    )
    
    # Type d'action
    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES,
        verbose_name='Action'
    )
    
    # Raison de l'action
    reason = models.TextField(
        verbose_name='Raison'
    )
    
    # Date
    timestamp = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Date/Heure'
    )
    
    class Meta:
        verbose_name = "Action Admin"
        verbose_name_plural = "Actions Admin"
        ordering = ['-timestamp']
    
    def __str__(self):
        target = self.target_player.user.username if self.target_player else 'Joueur supprimé'
        admin = self.admin.username if self.admin else 'Admin supprimé'
        return f"{self.get_action_display()} - {target} par {admin}"