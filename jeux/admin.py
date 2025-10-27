# ============= game/admin.py =============
"""
Configuration de l'interface d'administration avec Jazzmin
Interface complète pour gérer les joueurs, sessions, scores et actions
"""

from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from django.db.models import Count, Q
from .models import Player, GameSession, Score, ActionLog

# ===========================
# ADMIN UTILISATEURS
# ===========================

# Désenregistrer le User par défaut pour le personnaliser
admin.site.unregister(User)

@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    """
    Administration des utilisateurs avec statut joueur
    """
    list_display = [
        'username', 
        'email', 
        'player_status', 
        'is_staff', 
        'is_active',
        'date_joined'
    ]
    list_filter = [
        'is_staff', 
        'is_superuser', 
        'is_active', 
        'date_joined'
    ]
    search_fields = [
        'username', 
        'email', 
        'first_name', 
        'last_name'
    ]
    
    def player_status(self, obj):
        """Affiche le statut du joueur associé"""
        try:
            player = obj.player
            if player.is_blocked:
                return format_html(
                    '<span style="color: red; font-weight: bold;">🚫 Bloqué</span>'
                )
            return format_html(
                '<span style="color: green; font-weight: bold;">✓ Actif</span>'
            )
        except Player.DoesNotExist:
            return format_html(
                '<span style="color: gray;">⚠️ Pas de profil joueur</span>'
            )
    
    player_status.short_description = 'Statut Joueur'


# ===========================
# ADMIN JOUEURS
# ===========================

@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    """
    Administration complète des joueurs
    Fonctionnalités: Bloquer, Débloquer, Supprimer, Reset scores
    """
    
    # Affichage dans la liste
    list_display = [
        'user_link',
        'avatar',
        'total_score',
        'games_played',
        'games_won',
        'win_rate_display',
        'is_blocked_display',
        'last_active'
    ]
    
    # Filtres dans la sidebar
    list_filter = [
        'is_blocked',
        'created_at',
        'last_active'
    ]
    
    # Recherche
    search_fields = [
        'user__username',
        'user__email',
        'user__first_name',
        'user__last_name'
    ]
    
    # Champs en lecture seule
    readonly_fields = [
        'total_score',
        'games_played',
        'games_won',
        'created_at',
        'last_active',
        'win_rate_display'
    ]
    
    # Actions disponibles
    actions = [
        'block_players',
        'unblock_players',
        'reset_scores',
        'delete_selected_players'
    ]
    
    # Organisation des champs dans le formulaire
    fieldsets = (
        ('👤 Informations Joueur', {
            'fields': ('user', 'avatar')
        }),
        ('🚫 Blocage', {
            'fields': ('is_blocked', 'blocked_reason'),
            'classes': ('wide',)
        }),
        ('📊 Statistiques', {
            'fields': (
                'total_score',
                'games_played',
                'games_won',
                'win_rate_display'
            ),
            'classes': ('collapse',)
        }),
        ('📅 Dates', {
            'fields': ('created_at', 'last_active'),
            'classes': ('collapse',)
        }),
    )
    
    # ===== MÉTHODES D'AFFICHAGE =====
    
    def user_link(self, obj):
        """Lien vers la page utilisateur"""
        url = reverse('admin:auth_user_change', args=[obj.user.id])
        return format_html(
            '<a href="{}" style="font-weight: bold;">{}</a>',
            url,
            obj.user.username
        )
    user_link.short_description = '👤 Utilisateur'
    
    def win_rate_display(self, obj):
        """Affiche le taux de victoire avec couleur"""
        rate = obj.win_rate
        if rate >= 70:
            color = 'green'
            icon = '🏆'
        elif rate >= 50:
            color = 'orange'
            icon = '⭐'
        elif rate >= 30:
            color = 'darkorange'
            icon = '📈'
        else:
            color = 'red'
            icon = '📉'
        
        return format_html(
            '<span style="color: {}; font-weight: bold;">{} {:.1f}%</span>',
            color,
            icon,
            rate
        )
    win_rate_display.short_description = '📊 Taux de victoire'
    
    def is_blocked_display(self, obj):
        """Affiche le statut de blocage"""
        if obj.is_blocked:
            return format_html(
                '<span style="background-color: #ffebee; color: #c62828; '
                'padding: 5px 10px; border-radius: 5px; font-weight: bold;">'
                '🚫 BLOQUÉ'
                '</span>'
            )
        return format_html(
            '<span style="background-color: #e8f5e9; color: #2e7d32; '
            'padding: 5px 10px; border-radius: 5px; font-weight: bold;">'
            '✓ ACTIF'
            '</span>'
        )
    is_blocked_display.short_description = '🎯 Statut'
    
    # ===== ACTIONS ADMIN =====
    
    @admin.action(description='🚫 Bloquer les joueurs sélectionnés')
    def block_players(self, request, queryset):
        """Bloque les joueurs sélectionnés"""
        count = 0
        for player in queryset:
            if not player.is_blocked:
                player.is_blocked = True
                player.blocked_reason = 'Blocage par action administrative'
                player.save()
                
                # Enregistrer l'action
                ActionLog.objects.create(
                    admin=request.user,
                    target_player=player,
                    action='block',
                    reason='Blocage par action groupée depuis l\'admin'
                )
                count += 1
        
        self.message_user(
            request,
            f'✅ {count} joueur(s) bloqué(s) avec succès',
            level='success'
        )
    
    @admin.action(description='✓ Débloquer les joueurs sélectionnés')
    def unblock_players(self, request, queryset):
        """Débloque les joueurs sélectionnés"""
        count = 0
        for player in queryset:
            if player.is_blocked:
                player.is_blocked = False
                player.blocked_reason = ''
                player.save()
                
                # Enregistrer l'action
                ActionLog.objects.create(
                    admin=request.user,
                    target_player=player,
                    action='unblock',
                    reason='Déblocage par action groupée depuis l\'admin'
                )
                count += 1
        
        self.message_user(
            request,
            f'✅ {count} joueur(s) débloqué(s) avec succès',
            level='success'
        )
    
    @admin.action(description='🔄 Réinitialiser les scores')
    def reset_scores(self, request, queryset):
        """Réinitialise les scores des joueurs"""
        count = queryset.count()
        
        for player in queryset:
            player.total_score = 0
            player.games_played = 0
            player.games_won = 0
            player.save()
            
            # Enregistrer l'action
            ActionLog.objects.create(
                admin=request.user,
                target_player=player,
                action='score_reset',
                reason='Réinitialisation des scores par action groupée'
            )
        
        self.message_user(
            request,
            f'✅ Scores de {count} joueur(s) réinitialisés',
            level='success'
        )
    
    @admin.action(description='🗑️ Supprimer les joueurs sélectionnés')
    def delete_selected_players(self, request, queryset):
        """Supprime les joueurs et leurs comptes utilisateurs"""
        count = queryset.count()
        usernames = [player.user.username for player in queryset]
        
        for player in queryset:
            # Enregistrer l'action avant suppression
            ActionLog.objects.create(
                admin=request.user,
                target_player=None,  # Le joueur sera supprimé
                action='delete',
                reason=f'Suppression du joueur {player.user.username}'
            )
            
            # Supprimer le User (le Player sera supprimé en cascade)
            player.user.delete()
        
        self.message_user(
            request,
            f'✅ {count} joueur(s) supprimé(s): {", ".join(usernames)}',
            level='success'
        )


# ===========================
# ADMIN SESSIONS DE JEU
# ===========================

@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    """
    Administration des sessions de jeu
    """
    
    list_display = [
        'session_id',
        'status_display',
        'players_count',
        'winner_display',
        'duration_display',
        'created_at'
    ]
    
    list_filter = [
        'status',
        'created_at',
        'finished_at'
    ]
    
    search_fields = [
        'session_id',
        'winner__user__username'
    ]
    
    readonly_fields = [
        'session_id',
        'created_at',
        'duration_display'
    ]
    
    filter_horizontal = ['players']
    
    actions = [
        'cancel_sessions',
        'finish_sessions'
    ]
    
    fieldsets = (
        ('🎮 Session', {
            'fields': ('session_id', 'status', 'max_players', 'players')
        }),
        ('🏆 Résultat', {
            'fields': ('winner',)
        }),
        ('📅 Dates', {
            'fields': ('created_at', 'started_at', 'finished_at', 'duration_display'),
            'classes': ('collapse',)
        }),
    )
    
    def status_display(self, obj):
        """Affiche le statut avec couleur"""
        status_config = {
            'waiting': ('⏳', 'orange', 'En attente'),
            'playing': ('▶️', 'green', 'En cours'),
            'finished': ('✓', 'blue', 'Terminée'),
            'cancelled': ('❌', 'red', 'Annulée'),
        }
        
        icon, color, label = status_config.get(
            obj.status,
            ('', 'gray', obj.status)
        )
        
        return format_html(
            '<span style="color: {}; font-weight: bold;">{} {}</span>',
            color,
            icon,
            label
        )
    status_display.short_description = '📊 Statut'
    
    def players_count(self, obj):
        """Affiche le nombre de joueurs"""
        count = obj.players.count()
        percentage = (count / obj.max_players) * 100 if obj.max_players > 0 else 0
        
        color = 'green' if count == obj.max_players else 'orange'
        
        return format_html(
            '<strong style="color: {};">{}/{}</strong> <small>({}%)</small>',
            color,
            count,
            obj.max_players,
            int(percentage)
        )
    players_count.short_description = '👥 Joueurs'
    
    def winner_display(self, obj):
        """Affiche le gagnant"""
        if obj.winner:
            return format_html(
                '🏆 <strong>{}</strong>',
                obj.winner.user.username
            )
        return format_html('<span style="color: gray;">-</span>')
    winner_display.short_description = '🏆 Gagnant'
    
    def duration_display(self, obj):
        """Affiche la durée"""
        return obj.duration
    duration_display.short_description = '⏱️ Durée'
    
    @admin.action(description='❌ Annuler les sessions')
    def cancel_sessions(self, request, queryset):
        """Annule les sessions sélectionnées"""
        count = queryset.update(
            status='cancelled',
            finished_at=timezone.now()
        )
        self.message_user(
            request,
            f'✅ {count} session(s) annulée(s)',
            level='success'
        )
    
    @admin.action(description='✓ Terminer les sessions')
    def finish_sessions(self, request, queryset):
        """Termine les sessions sélectionnées"""
        count = queryset.update(
            status='finished',
            finished_at=timezone.now()
        )
        self.message_user(
            request,
            f'✅ {count} session(s) terminée(s)',
            level='success'
        )


# ===========================
# ADMIN SCORES
# ===========================

@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    """
    Administration des scores
    """
    
    list_display = [
        'player_link',
        'session_link',
        'points_display',
        'rank_display',
        'recorded_at'
    ]
    
    list_filter = [
        'rank',
        'recorded_at',
        'session__status'
    ]
    
    search_fields = [
        'player__user__username',
        'session__session_id'
    ]
    
    readonly_fields = ['recorded_at']
    
    def player_link(self, obj):
        """Lien vers le joueur"""
        url = reverse('admin:game_player_change', args=[obj.player.id])
        return format_html(
            '<a href="{}" style="font-weight: bold;">{}</a>',
            url,
            obj.player.user.username
        )
    player_link.short_description = '👤 Joueur'
    
    def session_link(self, obj):
        """Lien vers la session"""
        url = reverse('admin:game_gamesession_change', args=[obj.session.id])
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.session.session_id
        )
    session_link.short_description = '🎮 Session'
    
    def points_display(self, obj):
        """Affiche les points avec style"""
        return format_html(
            '<strong style="font-size: 16px; color: #1976d2;">{} pts</strong>',
            obj.points
        )
    points_display.short_description = '🎯 Points'
    
    def rank_display(self, obj):
        """Affiche le rang avec médaille"""
        medals = {1: '🥇', 2: '🥈', 3: '🥉'}
        medal = medals.get(obj.rank, '📍')
        return format_html(
            '<span style="font-size: 18px;">{} #{}</span>',
            medal,
            obj.rank
        )
    rank_display.short_description = '🏅 Rang'


# ===========================
# ADMIN JOURNAL DES ACTIONS
# ===========================

@admin.register(ActionLog)
class ActionLogAdmin(admin.ModelAdmin):
    """
    Journal des actions administratives
    Lecture seule - pour traçabilité
    """
    
    list_display = [
        'timestamp',
        'admin_link',
        'action_display',
        'target_player',
        'reason_short'
    ]
    
    list_filter = [
        'action',
        'timestamp'
    ]
    
    search_fields = [
        'admin__username',
        'target_player__user__username',
        'reason'
    ]
    
    readonly_fields = [
        'admin',
        'target_player',
        'action',
        'reason',
        'timestamp'
    ]
    
    # Désactiver l'ajout/suppression
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def admin_link(self, obj):
        """Lien vers l'admin qui a fait l'action"""
        if obj.admin:
            url = reverse('admin:auth_user_change', args=[obj.admin.id])
            return format_html(
                '<a href="{}" style="font-weight: bold;">{}</a>',
                url,
                obj.admin.username
            )
        return '-'
    admin_link.short_description = '👮 Admin'
    
    def action_display(self, obj):
        """Affiche l'action avec couleur"""
        action_config = {
            'block': ('🚫', 'red', 'BLOCAGE'),
            'unblock': ('✓', 'green', 'DÉBLOCAGE'),
            'delete': ('🗑️', 'darkred', 'SUPPRESSION'),
            'score_reset': ('🔄', 'orange', 'RESET SCORE'),
            'warning': ('⚠️', 'yellow', 'AVERTISSEMENT'),
        }
        
        icon, color, label = action_config.get(
            obj.action,
            ('', 'black', obj.get_action_display())
        )
        
        return format_html(
            '<span style="background-color: {}; color: white; '
            'padding: 4px 8px; border-radius: 4px; font-weight: bold;">'
            '{} {}'
            '</span>',
            color,
            icon,
            label
        )
    action_display.short_description = '⚡ Action'
    
    def reason_short(self, obj):
        """Affiche la raison (tronquée si trop longue)"""
        if len(obj.reason) > 60:
            return format_html(
                '<span title="{}">{}</span>',
                obj.reason,
                obj.reason[:60] + '...'
            )
        return obj.reason
    reason_short.short_description = '📝 Raison'


# ===========================
# PERSONNALISATION DU SITE ADMIN
# ===========================

admin.site.site_header = "🎮 Administration du Jeu Multi-joueurs"
admin.site.site_title = "Game Admin"
admin.site.index_title = "Tableau de bord - Contrôle total"