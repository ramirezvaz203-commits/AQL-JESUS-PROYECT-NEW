"""
=============================================================================
VISTAS: PANEL PRINCIPAL / MENÚ CENTRAL - NIDEC AQL
Dashboard central con métricas operativas y catálogo modular de accesos.
=============================================================================
"""

from django.shortcuts import render
from listado.models import MaterialInspec
from registro_inspeccion.models import RegistroInspeccion
from modulo_principal.models import tblrec_caracteristicas1


def index_view(request):
    """
    Renderiza el Menú Principal y Dashboard Corporativo.
    Proporciona métricas rápidas del estado de la planta y accesos directos
    a los módulos del sistema de calidad.
    """
    try:
        total_pendientes = MaterialInspec.objects.count()
        total_urgentes = MaterialInspec.objects.filter(Prioridad=1).count()
        total_historico = RegistroInspeccion.objects.count()
        total_caracteristicas = tblrec_caracteristicas1.objects.count()
    except Exception:
        total_pendientes = 0
        total_urgentes = 0
        total_historico = 0
        total_caracteristicas = 0

    context = {
        'total_pendientes': total_pendientes,
        'total_urgentes': total_urgentes,
        'total_historico': total_historico,
        'total_caracteristicas': total_caracteristicas,
    }

    return render(request, 'main/index.html', context)