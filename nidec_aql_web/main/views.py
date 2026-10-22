"""
=============================================================================
VISTAS: PANEL PRINCIPAL / MENÚ CENTRAL - NIDEC AQL
Dashboard central con catálogo modular de accesos y estado del sistema.
=============================================================================
"""

from django.shortcuts import render


def index_view(request):
    """
    Renderiza el Menú Principal y Dashboard Corporativo.
    Proporciona accesos directos a los módulos del sistema de calidad.
    """
    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False):
        auditor_nombre = user.username
    else:
        session = getattr(request, 'session', None)
        auditor_nombre = session.get('usuario_autenticado') if session and hasattr(session, 'get') else None

    if not auditor_nombre:
        auditor_nombre = 'Auditor de Calidad'

    context = {
        'auditor_nombre': auditor_nombre,
    }

    return render(request, 'main/index.html', context)
