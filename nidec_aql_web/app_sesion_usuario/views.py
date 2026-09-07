from django.shortcuts import render, redirect
from django.contrib import messages
from .models import UsuarioAQL

def login(request):
    if request.method == 'POST':
        uNum = request.POST.get('uNum')
        uPass = request.POST.get('uPass')
        try:
            usuario = UsuarioAQL.objects.get(uNum=uNum, uPass=uPass)
            messages.success(request, 'Inicio de sesión exitoso')
            return redirect('dashboard')  # Ajusta la URL según tu configuración
        except UsuarioAQL.DoesNotExist:
            messages.error(request, 'Credenciales incorrectas')
    return render(request, 'app_sesion_usuario/templates/login.html')
