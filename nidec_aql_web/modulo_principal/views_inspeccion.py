# modulo_principal/views.py

from django.shortcuts import render
from datetime import datetime
from modulo_principal.models import caracteristicas
from listado.models import MaterialInspec # Tu modelo base de recibos
from modulo_principal.utils import obtener_muestra_aql

def inspeccion_fase3_view(request, id_principal):
    # 1. Recuperar la información base del ítem (desde SQL o desde la sesión)
    registro_base = MaterialInspec.objects.filter(id=id_principal).first()
    
    # 2. Identificar el tipo de componente por la inicial del Num_Parte
    num_parte = registro_base.Item if registro_base else "Desconocido"
    # componente_tipo = "Definir lógica..." 
    # Ejemplo: if num_parte.startswith('M'): componente_tipo = 'Motor'
    
    # 3. Obtener la cantidad confirmada previamente por el auditor (desde la sesión)
    # Asumiendo que la guardaste en request.session['items_auditados'] en la Fase 1
    items_sesion = request.session.get('items_auditados', {})
    datos_temporales = items_sesion.get(str(id_principal), {})
    cantidad_lote_confirmada = datos_temporales.get('SubT_Car', registro_base.qty if registro_base else 0)
    
    # 4. Cálculos AQL (Variables simuladas, debes reemplazarlas con la lógica de tu BD para saber qué AQL usa el N.P.)
    aql_medible_nivel = 10.00 
    aql_visual_nivel = 10.0  
    
    muestra_medible = obtener_muestra_aql(cantidad_lote_confirmada, aql_medible_nivel)
    muestra_visual = obtener_muestra_aql(cantidad_lote_confirmada, aql_visual_nivel)

    # 5. Obtener el listado de características medibles y visuales de la base de datos
    caracteristicas_lista = caracteristicas.objects.filter(num_parte=num_parte)

    # 6. Preparar todos los datos para inyectarlos en el HTML
    context = {
        # Datos estáticos a mostrar
        'auditor': 'Usuario Actual', # Reemplazar con request.user.username cuando tengas login
        'num_parte': num_parte,
        'cantidad_lote': cantidad_lote_confirmada,
        'fecha_inspeccion': datetime.now().strftime("%m/%d/%Y"),
        'proveedor': registro_base.Supplier if registro_base else "N/A",
        
        # Datos AQL
        'aql_medible': aql_medible_nivel,
        'aql_visual': aql_visual_nivel,
        'muestra_medible': muestra_medible,
        'muestra_visual': muestra_visual,
        
        # Listas para el recuadro de la derecha
        'caracteristicas': caracteristicas_lista,
        
        # Inicialización de contadores
        'malos_medibles': 0,
        'malos_visuales': 0
    }
    
    return render(request, 'modulo_principal/fase3_inspeccion.html', context)