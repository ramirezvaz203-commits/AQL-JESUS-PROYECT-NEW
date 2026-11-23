"""
=============================================================================
LÓGICA DE CONTROL SKIP-LOT (9 SALTEOS CONSECUTIVOS) - NIDEC AQL
Capa de Servicios y Lógica de Negocio de Calidad
=============================================================================
Implementa el control de inspección reducida (Skip-Lot) para cada número de parte
y proveedor:
1. Si skip_lot_habilitado == False:
   Inspección obligatoria lote a lote bajo matriz C=0.
2. Si skip_lot_habilitado == True:
   Se otorgan 9 inspecciones de Skip-Lot seguidas (salteos automáticos directos
   a inventario). Al completarse 9 salteos seguidos, el siguiente lote (10°) se
   somete a inspección física obligatoria (auditoría de control C=0).
   Al aprobarse la auditoría, el ciclo se reinicia (otros 9 salteos seguidos).
=============================================================================
"""

import random
from datetime import datetime
from typing import Optional, Dict, Any

from django.db import transaction
from django.db.models import Q
from django.contrib.admin.models import LogEntry, ADDITION
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from adm_numeros.models import tblrec_partprov, tblrec_catalogonp
from listado_inspeccion.utils import obtener_muestra_aql
from nidec_aql_web.timezone_utils import ahora_local


# =============================================================================
# CONSTANTES DE ESTADO Y DECISIÓN
# =============================================================================

ESTADO_CALIFICANDO = 'CALIFICANDO'
ESTADO_SKIP_LOT = 'SKIP_LOT'
ESTADO_INTERRUMPIDO = 'INTERRUMPIDO'

ESTADOS_VALIDOS = {ESTADO_CALIFICANDO, ESTADO_SKIP_LOT, ESTADO_INTERRUMPIDO}

DECISION_INSPECCIONAR = 'INSPECCIONAR'
DECISION_SALTAR = 'SALTAR'

# Límite fijo de inspecciones Skip-Lot seguidas antes de requerir auditoría
MAX_SALTEOS_CONSECUTIVOS = 9


# =============================================================================
# FUNCIÓN 1: EVALUACIÓN DE RECEPCIÓN DE LOTE (SKIP-LOT)
# =============================================================================

def evaluar_lote_skiplot(
    partprov: tblrec_partprov,
    cantidad_lote: int,
    nivel_aql: Optional[float] = None,
    rand_val: Optional[float] = None,
    inspeccion_iniciada: bool = False
) -> Dict[str, Any]:
    """
    Evalúa si un lote debe ser INSPECCIONADO o SALTADO (Skip-Lot):
    - Si skip_lot_habilitado es False: Fuerza inspección normal C=0.
    - Si inspeccion_iniciada es True (al menos una característica evaluada): Fuerza
      INSPECCIONAR para evitar que una inspección pendiente vuelva a abrir Skip-Lot.
    - Si skip_lot_habilitado es True:
      - Los primeros 9 lotes son SALTAR (Skip-Lot directo a inventario).
      - El 10° lote es INSPECCIONAR (auditoría de control C=0).
    """
    if not isinstance(partprov, tblrec_partprov):
        raise TypeError("El argumento 'partprov' debe ser una instancia de tblrec_partprov.")

    cantidad_lote = max(0, int(cantidad_lote or 0))

    # Determinar AQL aplicable para C=0
    if nivel_aql is None:
        nivel_aql = partprov.aql_actual_visual or partprov.aql_actual_medible or 1.0

    # Calcular muestra 'n' bajo la tabla oficial C=0
    muestra_c0 = obtener_muestra_aql(cantidad_lote, nivel_aql) if cantidad_lote > 0 else 0

    # -------------------------------------------------------------------------
    # CASO 1: Skip-Lot deshabilitado para este Número de Parte y Proveedor
    # -------------------------------------------------------------------------
    if not partprov.skip_lot_habilitado:
        if partprov.estado_skiplot != ESTADO_CALIFICANDO:
            partprov.estado_skiplot = ESTADO_CALIFICANDO
            partprov.save(update_fields=['estado_skiplot'])

        return {
            'decision': DECISION_INSPECCIONAR,
            'tamano_muestra': muestra_c0,
            'auditoria_sorpresa': False,
            'estado_skiplot': ESTADO_CALIFICANDO,
            'motivo': 'Skip-Lot deshabilitado para este número de parte y proveedor. Inspección normal obligatoria.',
            'skip_lot_habilitado': False,
            'rand_generado': None,
            'frecuencia_limite': None,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
        }

    # -------------------------------------------------------------------------
    # CASO 2: Skip-Lot habilitado (9 salteos seguidos y 1 inspección de control)
    # -------------------------------------------------------------------------
    racha_salteos = partprov.lotes_consecutivos_aprobados or 0

    # Si la inspección física ya fue iniciada (al menos una característica evaluada),
    # no permitir salteo Skip-Lot al reingresar a la inspección pendiente.
    if inspeccion_iniciada:
        return {
            'decision': DECISION_INSPECCIONAR,
            'tamano_muestra': muestra_c0,
            'auditoria_sorpresa': False,
            'estado_skiplot': partprov.estado_skiplot or ESTADO_SKIP_LOT,
            'motivo': (
                f"Inspección física ya iniciada con al menos una característica evaluada "
                f"para {partprov.num_parte_id} ({partprov.proveedor}). Se continúa auditoría C=0."
            ),
            'skip_lot_habilitado': True,
            'inspeccion_iniciada': True,
            'rand_generado': None,
            'frecuencia_limite': 0.10,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
            'racha_actual': racha_salteos,
            'meta_lotes': MAX_SALTEOS_CONSECUTIVOS,
        }

    # Soporte para inyección aleatoria en tests o auditorías sorpresa probabilísticas
    if rand_val is not None and float(rand_val) <= 0.10:
        return {
            'decision': DECISION_INSPECCIONAR,
            'tamano_muestra': muestra_c0,
            'auditoria_sorpresa': True,
            'estado_skiplot': ESTADO_SKIP_LOT,
            'motivo': f'Auditoría sorpresa de Skip-Lot por dado probabilístico ({float(rand_val):.2f} <= 0.10).',
            'skip_lot_habilitado': True,
            'rand_generado': round(float(rand_val), 4),
            'frecuencia_limite': 0.10,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
            'racha_actual': racha_salteos,
            'meta_lotes': MAX_SALTEOS_CONSECUTIVOS,
        }

    # Si aún no se completan los 9 salteos seguidos -> SALTAR (Skip-Lot)
    if racha_salteos < MAX_SALTEOS_CONSECUTIVOS:
        return {
            'decision': DECISION_SALTAR,
            'tamano_muestra': 0,
            'auditoria_sorpresa': False,
            'estado_skiplot': ESTADO_SKIP_LOT,
            'motivo': (
                f"Skip-Lot activo: salteo #{racha_salteos + 1} de {MAX_SALTEOS_CONSECUTIVOS} consecutivos "
                f"para {partprov.num_parte_id} ({partprov.proveedor}). Aprobación directa a inventario."
            ),
            'skip_lot_habilitado': True,
            'rand_generado': None,
            'frecuencia_limite': 0.10,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
            'racha_actual': racha_salteos,
            'meta_lotes': MAX_SALTEOS_CONSECUTIVOS,
        }

    # Al alcanzar 9 salteos seguidos -> INSPECCIONAR el 10° lote
    return {
        'decision': DECISION_INSPECCIONAR,
        'tamano_muestra': muestra_c0,
        'auditoria_sorpresa': True,
        'estado_skiplot': ESTADO_SKIP_LOT,
        'motivo': (
            f"Auditoría aleatoria de control: se completaron {MAX_SALTEOS_CONSECUTIVOS} salteos de Skip-Lot seguidos "
            f"para {partprov.num_parte_id} ({partprov.proveedor}). Corresponde inspección física obligatoria (C=0)."
        ),
        'skip_lot_habilitado': True,
        'rand_generado': None,
        'frecuencia_limite': 0.10,
        'nivel_aql': nivel_aql,
        'cantidad_lote': cantidad_lote,
        'racha_actual': racha_salteos,
        'meta_lotes': MAX_SALTEOS_CONSECUTIVOS,
    }


# =============================================================================
# FUNCIÓN 2: PROCESAMIENTO TRAS INSPECCIÓN FÍSICA OBLIGATORIA
# =============================================================================

def procesar_resultado_inspeccion(
    partprov: tblrec_partprov,
    aprobado: bool,
    piezas_auditadas: int = 0
) -> Dict[str, Any]:
    """
    Actualiza el ciclo Skip-Lot tras realizarse una inspección física:
    - Si aprobado: Reinicia el contador a 0 para otorgar otros 9 salteos seguidos.
    - Si rechazado: Mantiene el contador en 9 para obligar a inspeccionar el siguiente lote.
    """
    if not isinstance(partprov, tblrec_partprov):
        raise TypeError("El argumento 'partprov' debe ser una instancia de tblrec_partprov.")

    with transaction.atomic():
        partprov_db = tblrec_partprov.objects.select_for_update().filter(pk=partprov.pk).first()
        instancia = partprov_db or partprov

        if not instancia.skip_lot_habilitado:
            instancia.estado_skiplot = ESTADO_CALIFICANDO
            instancia.lotes_consecutivos_aprobados = 0
            instancia.save(update_fields=['estado_skiplot', 'lotes_consecutivos_aprobados'])
            return {
                'estado_anterior': ESTADO_CALIFICANDO,
                'estado_nuevo': ESTADO_CALIFICANDO,
                'transicion_ocurrida': False,
                'lotes_consecutivos_aprobados': 0,
                'mensaje': 'Skip-Lot deshabilitado: inspección normal registrada.',
                'skip_lot_habilitado': False,
            }

        if aprobado:
            # Auditoría aprobada: se reinicia el ciclo para 9 nuevos salteos seguidos
            instancia.lotes_consecutivos_aprobados = 0
            instancia.estado_skiplot = ESTADO_SKIP_LOT
            mensaje = f"Auditoría aprobada. Se reinicia el ciclo Skip-Lot (9 salteos disponibles)."
        else:
            # Auditoría rechazada: se mantiene en requerimiento de inspección
            instancia.lotes_consecutivos_aprobados = MAX_SALTEOS_CONSECUTIVOS
            instancia.estado_skiplot = ESTADO_INTERRUMPIDO
            mensaje = f"Lote rechazado. Inspección obligatoria requerida para el siguiente lote."

        instancia.save(update_fields=['lotes_consecutivos_aprobados', 'estado_skiplot'])

        partprov.lotes_consecutivos_aprobados = instancia.lotes_consecutivos_aprobados
        partprov.estado_skiplot = instancia.estado_skiplot

    return {
        'estado_anterior': ESTADO_SKIP_LOT,
        'estado_nuevo': instancia.estado_skiplot,
        'transicion_ocurrida': False,
        'lotes_consecutivos_aprobados': instancia.lotes_consecutivos_aprobados,
        'mensaje': mensaje,
        'skip_lot_habilitado': True,
    }


def parse_lote_int(val) -> int:
    """
    Convierte una cadena de lote al valor numérico seguro para int(11).
    """
    if val is None:
        return 0
    digits = ''.join(c for c in str(val).strip() if c.isdigit())
    if digits:
        try:
            return int(digits[:9])
        except (ValueError, TypeError):
            return 0
    return 0


# =============================================================================
# FUNCIÓN 3: APROBACIÓN DIRECTA AUTOMÁTICA POR SALTEO DE LOTE (SKIP-LOT)
# =============================================================================

def procesar_salteo_automatico(
    partprov: tblrec_partprov,
    material_inspec,
    lote_str: str = "0",
    inspector_nombre: str = "Sistema Skip-Lot",
    usuario_django=None,
    id_material=None,
    uom_str: str = ""
) -> Any:
    """
    Ejecuta la aprobación inmediata para inventario cuando un lote califica como SALTAR (Skip-Lot):
    1. Crea el registro en tblrec_registros con dictamen 'ACEPTADO' y descripción 'SKIPLOT'.
    2. Incrementa el contador de salteos consecutivos aprobados.
    3. Remueve el lote de ColaInspeccion y MaterialInspec.
    4. Registra auditoría en django_admin_log.
    """
    from reportes.models import RegistroInspeccion
    from listado_inspeccion.models import MaterialInspec, ColaInspeccion

    num_parte = getattr(material_inspec, 'Item', None) or getattr(material_inspec, 'num_parte', None) or partprov.num_parte_id
    proveedor = getattr(material_inspec, 'Supplier', None) or getattr(material_inspec, 'proveedor', None) or partprov.proveedor
    id_mat = id_material or getattr(material_inspec, 'id', None) or getattr(material_inspec, 'material_id_orig', None) or getattr(material_inspec, 'material_id', None) or getattr(material_inspec, 'pk', None)

    # Catálogo maestro
    catalogo = tblrec_catalogonp.objects.filter(num_parte=num_parte).first()
    desc_componente = catalogo.descripcion if catalogo and catalogo.descripcion else 'N/A'
    lote_val = str(lote_str).strip() if lote_str is not None else ''
    lote_final = (lote_val[:100] if lote_val else '0')

    cant_lote = str(getattr(material_inspec, 'qty', None) or getattr(material_inspec, 'cantidad_confirmada', None) or 0)
    uom_lote = str((uom_str or '').strip() or getattr(material_inspec, 'uom_capturado', None) or getattr(material_inspec, 'UOm', None) or 'Each')
    aql_med = str(getattr(partprov, 'aql_actual_medible', None) or getattr(partprov, 'aql_orig_medible', None) or '1.0')
    aql_vis = str(getattr(partprov, 'aql_actual_visual', None) or getattr(partprov, 'aql_orig_visual', None) or '1.0')
    # Garantizar fecha de manufactura timezone-aware para evitar RuntimeWarning con USE_TZ=True
    f_manuf = getattr(material_inspec, 'DateT', None) or getattr(material_inspec, 'Fecha', None) or timezone.now()
    if isinstance(f_manuf, datetime) and timezone.is_naive(f_manuf):
        f_manuf = timezone.make_aware(f_manuf)

    # Resolver planta del lote (10 = Reynosa, 20 = Embraco Monterrey) y fallback al perfil del auditor
    planta_lote = getattr(material_inspec, 'tipo', None)
    if planta_lote not in (10, 20):
        from listado_inspeccion.utils import obtener_planta_usuario
        planta_lote = obtener_planta_usuario(usuario_django)

    # Preservar el Sub-ID de 6 dígitos generado en ColaInspeccion o asignar uno nuevo
    sub_id_lote = getattr(material_inspec, 'id_subitem', None)
    if not sub_id_lote and id_mat:
        cola_obj = ColaInspeccion.objects.filter(
            Q(material_id=id_mat) | Q(material_id_orig=id_mat)
        ).first()
        if cola_obj and cola_obj.id_subitem:
            sub_id_lote = cola_obj.id_subitem
    try:
        sub_id_int = int(sub_id_lote) if sub_id_lote is not None else None
    except (ValueError, TypeError):
        sub_id_int = None
    if not sub_id_int or not (100000 <= sub_id_int <= 999999):
        sub_id_int = random.randint(100000, 999999)

    with transaction.atomic():
        momento_salteo = ahora_local()
        nuevo_registro = RegistroInspeccion.objects.create(
            fecha=momento_salteo.strftime('%Y-%m-%d'),
            hora_inspeccion=momento_salteo.strftime('%H:%M:%S'),
            fecha_manufactura=f_manuf,
            num_or=None,
            num_desviacion=None,
            num_scar=None,
            descripcion="SKIPLOT",
            inspector=inspector_nombre[:50],
            lote=lote_final,
            proveedor=proveedor[:50],
            componente=desc_componente[:255],
            estado="ACEPTADO",
            num_parte=num_parte[:255],
            cantidad_lote=cant_lote[:53],
            tipo_lote=uom_lote[:50],
            aql_medible=aql_med[:53],
            aql_visual=aql_vis[:53],
            muestra_medible=0,
            muestra_visual=0,
            ppms_medibles="0.00 PPM",
            ppms_totales="0.00 PPM",
            planta=planta_lote,
            sub_id=sub_id_int,
        )

        # Incrementar contador de salteos consecutivos
        partprov.lotes_consecutivos_aprobados = (partprov.lotes_consecutivos_aprobados or 0) + 1
        partprov.save(update_fields=['lotes_consecutivos_aprobados'])

        # Limpiar colas operativas
        if id_mat:
            ColaInspeccion.objects.filter(
                Q(material_id=id_mat) | Q(material_id_orig=id_mat)
            ).delete()
            MaterialInspec.objects.filter(pk=id_mat).delete()

        # Registro en django_admin_log para trazabilidad
        if usuario_django and getattr(usuario_django, 'is_authenticated', False):
            try:
                ct = ContentType.objects.get_for_model(nuevo_registro)
                LogEntry.objects.create(
                    user_id=usuario_django.id,
                    content_type_id=ct.pk,
                    object_id=str(nuevo_registro.pk),
                    object_repr=f"Salteo Automático Lote {nuevo_registro.lote} ({nuevo_registro.num_parte})",
                    action_flag=ADDITION,
                    change_message="Aprobación inmediata para inventario por regla de salteo Skip-Lot (9 consecutivos)."
                )
            except Exception:
                pass

    return nuevo_registro
