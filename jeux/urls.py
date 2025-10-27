from django.urls import path
from . import views

urlpatterns = [
    path('pingpong/<str:session_id>/', views.pingpong_neon, name='pingpong_neon'),
]
