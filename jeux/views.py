from django.shortcuts import render

def pingpong_neon(request, session_id):
    return render(request, "jeux/pingpong_neon.html", {"session_id": session_id})
