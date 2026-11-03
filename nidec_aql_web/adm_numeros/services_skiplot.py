"""
=============================================================================
MOTOR DE DECISIONES DINÁMICO SKIP-LOT (ISO 2859-3) - NIDEC AQL
Capa de Servicios y Lógica de Negocio de Calidad
=============================================================================
Implementa el motor autónomo y probabilístico de Skip-Lot conforme a la norma
ISO 2859-3 y la matriz de muestreo AQL Aceptación Cero (C=0).

Fases del ciclo:
1. REGLA CERO: skip_lot_habilitado == False -> Fuerza inspección normal C=0 y estado 'CALIFICANDO'.
2. CALIFICANDO: Evaluación lote a lote. Triggers: racha >= meta_lotes_aprobados Y
   muestras_acumuladas >= meta_piezas_acumuladas -> Transición autónoma a 'SKIP_LOT'.
3. SKIP_LOT: Sorteo probabilístico con random.random() vs frecuencia_auditoria_limite:
   - rand > f -> SALTAR (Aprobación inmediata directa a inventario).
   - rand <= f -> INSPECCIONAR (Auditoría sorpresa con tabla C=0).
     - Si aprueba: Permanece en 'SKIP_LOT'.
     - Si falla: Penalización inmediata a 'INTERRUMPIDO' y reset de contadores a 0.
4. INTERRUMPIDO: Bloqueo de salteos, 100% de lotes inspeccionados bajo C=0.
   - Si racha consecutiva de recuperación alcanza 4 lotes aprobados -> Regreso autónomo a 'SKIP_LOT'.
=============================================================================
"""

import random
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, Any

from django.db import transaction
from django.db.models import Q
from django.contrib.admin.models import LogEntry, ADDITION
from django.contrib.contenttypes.models import ContentType

from adm_numeros.models import tblrec_partprov, tblrec_catalogonp
from listado_inspeccion.utils import obtener_muestra_aql


# =============================================================================
# CONSTANTES NORMATIVAS Y DE ESTADO
# =============================================================================

ESTADO_CALIFICANDO = 'CALIFICANDO'
ESTADO_SKIP_LOT = 'SKIP_LOT'
ESTADO_INTERRUMPIDO = 'INTERRUMPIDO'

ESTADOS_VALIDOS = {ESTADO_CALIFICANDO, ESTADO_SKIP_LOT, ESTADO_INTERRUMPIDO}

DECISION_INSPECCIONAR = 'INSPECCIONAR'
DECISION_SALTAR = 'SALTAR'

# Racha fija de recuperación para salir del estado INTERRUMPIDO (ISO 2859-3)
META_RECUPERACION_INTERRUMPIDO = 4

# Valores por defecto para umbrales
DEFAULT_FRECUENCIA_AUDITORIA = Decimal('0.2000')  # 20% (1 de cada 5 lotes)
DEFAULT_META_LOTES = 10
DEFAULT_META_PIEZAS = 100


# =============================================================================
# FUNCIÓN 1: EVALUACIÓN DE RECEPCIÓN DE LOTE (GENERADOR PROBABILÍSTICO C=0)
# =============================================================================

def evaluar_lote_skiplot(
    partprov: tblrec_partprov,
    cantidad_lote: int,
    nivel_aql: Optional[float] = None,
    rand_val: Optional[float] = None
) -> Dict[str, Any]:
    """
    Evalúa un lote de cantidad 'N' y determina si debe ser INSPECCIONADO o SALTADO,
    calculando el tamaño de muestra 'n' según la matriz C=0.

    Parámetros:
    - partprov: Instancia de tblrec_partprov asociada al número de parte y proveedor.
    - cantidad_lote: Cantidad física de piezas del lote (N).
    - nivel_aql: Nivel AQL a usar para C=0 (si es None, toma aql_actual_visual o aql_actual_medible).
    - rand_val: Número aleatorio inyectable [0.0, 1.0) para pruebas unitarias deterministas.
                Si es None, se genera dinámicamente con random.random().

    Retorna un diccionario con:
    - decision: 'INSPECCIONAR' o 'SALTAR'
    - tamano_muestra: 'n' piezas físicas a auditar (0 si se salta)
    - auditoria_sorpresa: True si fue seleccionado por el dado probabilístico en SKIP_LOT
    - estado_skiplot: Estado normativo actual del registro
    - motivo: Explicación técnica de la decisión
    - rand_generado: Valor aleatorio utilizado (si aplica)
    - frecuencia_limite: Umbral 'f' configurado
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
    # REGLA CERO (Filtro Maestro):
    # Si skip_lot_habilitado es False, forzar inspección normal lote a lote
    # y mantener/forzar el estado en 'CALIFICANDO'.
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
            'motivo': 'Skip-Lot deshabilitado por el supervisor: inspección normal lote a lote obligatoria.',
            'skip_lot_habilitado': False,
            'rand_generado': None,
            'frecuencia_limite': None,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
        }

    # Estado normativo actual (sanitizado)
    estado_actual = partprov.estado_skiplot or ESTADO_CALIFICANDO
    if estado_actual not in ESTADOS_VALIDOS:
        estado_actual = ESTADO_CALIFICANDO
        partprov.estado_skiplot = ESTADO_CALIFICANDO
        partprov.save(update_fields=['estado_skiplot'])

    # -------------------------------------------------------------------------
    # A) FASE 'CALIFICANDO'
    # Inspección lote a lote obligatoria hasta alcanzar metas acumuladas.
    # -------------------------------------------------------------------------
    if estado_actual == ESTADO_CALIFICANDO:
        meta_lotes = partprov.meta_lotes_aprobados or DEFAULT_META_LOTES
        meta_piezas = partprov.meta_piezas_acumuladas or DEFAULT_META_PIEZAS
        racha_actual = partprov.lotes_consecutivos_aprobados or 0
        piezas_actuales = partprov.muestras_acumuladas_visual or 0

        return {
            'decision': DECISION_INSPECCIONAR,
            'tamano_muestra': muestra_c0,
            'auditoria_sorpresa': False,
            'estado_skiplot': ESTADO_CALIFICANDO,
            'motivo': (
                f"Fase de Calificación activa: inspección obligatoria. "
                f"Progreso actual: {racha_actual}/{meta_lotes} lotes, {piezas_actuales}/{meta_piezas} piezas."
            ),
            'skip_lot_habilitado': True,
            'rand_generado': None,
            'frecuencia_limite': float(partprov.frecuencia_auditoria_limite or DEFAULT_FRECUENCIA_AUDITORIA),
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
            'racha_actual': racha_actual,
            'meta_lotes': meta_lotes,
            'piezas_acumuladas': piezas_actuales,
            'meta_piezas': meta_piezas,
        }

    # -------------------------------------------------------------------------
    # B) FASE 'SKIP_LOT'
    # Lógica probabilística autónoma con random.random().
    # -------------------------------------------------------------------------
    if estado_actual == ESTADO_SKIP_LOT:
        freq_limite_decimal = partprov.frecuencia_auditoria_limite if partprov.frecuencia_auditoria_limite is not None else DEFAULT_FRECUENCIA_AUDITORIA
        freq_limite = float(freq_limite_decimal)

        # Generar número aleatorio en [0.0, 1.0)
        dado = random.random() if rand_val is None else float(rand_val)

        # Caso B.1: dado > f -> SALTAR LOTE
        if dado > freq_limite:
            return {
                'decision': DECISION_SALTAR,
                'tamano_muestra': 0,
                'auditoria_sorpresa': False,
                'estado_skiplot': ESTADO_SKIP_LOT,
                'motivo': (
                    f"Salteo probabilístico exitoso (dado={dado:.4f} > frecuencia={freq_limite:.4f}). "
                    f"Lote liberado directamente para inventario."
                ),
                'skip_lot_habilitado': True,
                'rand_generado': round(dado, 4),
                'frecuencia_limite': freq_limite,
                'nivel_aql': nivel_aql,
                'cantidad_lote': cantidad_lote,
            }

        # Caso B.2: dado <= f -> INSPECCIÓN (Auditoría Sorpresa ISO 2859-3)
        return {
            'decision': DECISION_INSPECCIONAR,
            'tamano_muestra': muestra_c0,
            'auditoria_sorpresa': True,
            'estado_skiplot': ESTADO_SKIP_LOT,
            'motivo': (
                f"Auditoría sorpresa activada por muestreo probabilístico (dado={dado:.4f} <= frecuencia={freq_limite:.4f}). "
                f"Inspección obligatoria bajo tabla C=0."
            ),
            'skip_lot_habilitado': True,
            'rand_generado': round(dado, 4),
            'frecuencia_limite': freq_limite,
            'nivel_aql': nivel_aql,
            'cantidad_lote': cantidad_lote,
        }

    # -------------------------------------------------------------------------
    # C) FASE 'INTERRUMPIDO'
    # Bloqueo estricto de salteos: inspección del 100% de los lotes bajo C=0.
    # -------------------------------------------------------------------------
    racha_recuperacion = partprov.lotes_consecutivos_aprobados or 0
    return {
        'decision': DECISION_INSPECCIONAR,
        'tamano_muestra': muestra_c0,
        'auditoria_sorpresa': False,
        'estado_skiplot': ESTADO_INTERRUMPIDO,
        'motivo': (
            f"Fase de Penalización (INTERRUMPIDO): salteos bloqueados por falla previa. "
            f"Racha de recuperación: {racha_recuperacion}/{META_RECUPERACION_INTERRUMPIDO} lotes consecutivos conformes."
        ),
        'skip_lot_habilitado': True,
        'rand_generado': None,
        'frecuencia_limite': float(partprov.frecuencia_auditoria_limite or DEFAULT_FRECUENCIA_AUDITORIA),
        'nivel_aql': nivel_aql,
        'cantidad_lote': cantidad_lote,
        'racha_actual': racha_recuperacion,
        'meta_recuperacion': META_RECUPERACION_INTERRUMPIDO,
    }


# =============================================================================
# FUNCIÓN 2: PROCESAMIENTO DE TRANSICIONES Y ACTUALIZACIÓN DE ESTADO
# =============================================================================

def procesar_resultado_inspeccion(
    partprov: tblrec_partprov,
    aprobado: bool,
    piezas_auditadas: int = 0
) -> Dict[str, Any]:
    """
    Actualiza de forma autónoma y atómica el estado del ciclo Skip-Lot y los contadores
    tras recibir el dictamen de una inspección física (aprobado/rechazado).

    Parámetros:
    - partprov: Instancia de tblrec_partprov.
    - aprobado: True si el lote pasó la inspección (dictamen ACEPTADO), False si fue rechazado.
    - piezas_auditadas: Cantidad física 'n' de piezas inspeccionadas y conformes en este lote.

    Transiciones implementadas:
    - Regla Cero: Si skip_lot_habilitado es False, forzar 'CALIFICANDO'.
    - CALIFICANDO:
        Si aprueba: lotes_consecutivos += 1, muestras_acumuladas += n.
        Si racha >= meta_lotes Y muestras >= meta_piezas -> Transición a 'SKIP_LOT'.
        Si rechaza: reset racha=0, muestras=0.
    - SKIP_LOT:
        Si aprueba: Permanece en 'SKIP_LOT'.
        Si rechaza: Transición INMEDIATA a 'INTERRUMPIDO', reset racha=0, muestras=0.
    - INTERRUMPIDO:
        Si aprueba: lotes_consecutivos += 1.
        Si racha >= 4 -> Transición de REGRESO a 'SKIP_LOT'.
        Si rechaza: reset racha=0.
    """
    if not isinstance(partprov, tblrec_partprov):
        raise TypeError("El argumento 'partprov' debe ser una instancia de tblrec_partprov.")

    piezas_auditadas = max(0, int(piezas_auditadas or 0))
    estado_anterior = partprov.estado_skiplot or ESTADO_CALIFICANDO
    transicion_ocurrida = False
    cambio_estado_a = None

    with transaction.atomic():
        # Bloquear registro para actualización concurrente segura si es posible
        partprov_db = tblrec_partprov.objects.select_for_update().filter(pk=partprov.pk).first()
        instancia = partprov_db or partprov

        # ---------------------------------------------------------------------
        # REGLA CERO (Filtro Maestro)
        # ---------------------------------------------------------------------
        if not instancia.skip_lot_habilitado:
            instancia.estado_skiplot = ESTADO_CALIFICANDO
            if not aprobado:
                instancia.lotes_consecutivos_aprobados = 0
                instancia.muestras_acumuladas_visual = 0
            instancia.save()
            return {
                'estado_anterior': estado_anterior,
                'estado_nuevo': ESTADO_CALIFICANDO,
                'transicion_ocurrida': (estado_anterior != ESTADO_CALIFICANDO),
                'lotes_consecutivos_aprobados': instancia.lotes_consecutivos_aprobados,
                'muestras_acumuladas_visual': instancia.muestras_acumuladas_visual,
                'mensaje': 'Skip-Lot deshabilitado: registro mantenido en CALIFICANDO.',
                'skip_lot_habilitado': False,
            }

        estado_actual = instancia.estado_skiplot or ESTADO_CALIFICANDO

        # ---------------------------------------------------------------------
        # FASE 'CALIFICANDO'
        # ---------------------------------------------------------------------
        if estado_actual == ESTADO_CALIFICANDO:
            if aprobado:
                instancia.lotes_consecutivos_aprobados = (instancia.lotes_consecutivos_aprobados or 0) + 1
                instancia.muestras_acumuladas_visual = (instancia.muestras_acumuladas_visual or 0) + piezas_auditadas

                meta_lotes = instancia.meta_lotes_aprobados or DEFAULT_META_LOTES
                meta_piezas = instancia.meta_piezas_acumuladas or DEFAULT_META_PIEZAS

                # Trigger Automático Basado en Metas
                if (instancia.lotes_consecutivos_aprobados >= meta_lotes and 
                        instancia.muestras_acumuladas_visual >= meta_piezas):
                    instancia.estado_skiplot = ESTADO_SKIP_LOT
                    transicion_ocurrida = True
                    cambio_estado_a = ESTADO_SKIP_LOT
            else:
                instancia.lotes_consecutivos_aprobados = 0
                instancia.muestras_acumuladas_visual = 0

        # ---------------------------------------------------------------------
        # FASE 'SKIP_LOT'
        # ---------------------------------------------------------------------
        elif estado_actual == ESTADO_SKIP_LOT:
            if aprobado:
                # Mantiene estado SKIP_LOT
                pass
            else:
                # Falla en auditoría sorpresa: penalización inmediata y reset
                instancia.estado_skiplot = ESTADO_INTERRUMPIDO
                instancia.lotes_consecutivos_aprobados = 0
                instancia.muestras_acumuladas_visual = 0
                transicion_ocurrida = True
                cambio_estado_a = ESTADO_INTERRUMPIDO

        # ---------------------------------------------------------------------
        # FASE 'INTERRUMPIDO'
        # ---------------------------------------------------------------------
        elif estado_actual == ESTADO_INTERRUMPIDO:
            if aprobado:
                instancia.lotes_consecutivos_aprobados = (instancia.lotes_consecutivos_aprobados or 0) + 1

                # Trigger de Salida Autónoma: Racha de recuperación de 4 lotes
                if instancia.lotes_consecutivos_aprobados >= META_RECUPERACION_INTERRUMPIDO:
                    instancia.estado_skiplot = ESTADO_SKIP_LOT
                    transicion_ocurrida = True
                    cambio_estado_a = ESTADO_SKIP_LOT
            else:
                instancia.lotes_consecutivos_aprobados = 0

        instancia.save()

        # Reflejar cambios en la instancia original en memoria
        partprov.estado_skiplot = instancia.estado_skiplot
        partprov.lotes_consecutivos_aprobados = instancia.lotes_consecutivos_aprobados
        partprov.muestras_acumuladas_visual = instancia.muestras_acumuladas_visual

    mensaje_accion = f"Estado: {instancia.estado_skiplot}."
    if transicion_ocurrida:
        mensaje_accion = f"¡Transición de estado automática a '{cambio_estado_a}'!"

    return {
        'estado_anterior': estado_anterior,
        'estado_nuevo': instancia.estado_skiplot,
        'transicion_ocurrida': transicion_ocurrida,
        'lotes_consecutivos_aprobados': instancia.lotes_consecutivos_aprobados,
        'muestras_acumuladas_visual': instancia.muestras_acumuladas_visual,
        'meta_lotes_aprobados': instancia.meta_lotes_aprobados,
        'meta_piezas_acumuladas': instancia.meta_piezas_acumuladas,
        'mensaje': mensaje_accion,
        'skip_lot_habilitado': True,
    }


def parse_lote_int(val) -> int:
    """
    Convierte una cadena de lote al valor numérico seguro para la columna MySQL int(11).
    Extrae los dígitos (truncados a 9 dígitos para evitar overflow en signed 32-bit INT).
    Si no contiene dígitos numéricos, retorna 0.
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
# FUNCIÓN 3: APROBACIÓN DIRECTA AUTOMÁTICA POR SALTEO DE LOTE
# =============================================================================

def procesar_salteo_automatico(
    partprov: tblrec_partprov,
    material_inspec,
    lote_str: str = "0",
    inspector_nombre: str = "Sistema Skip-Lot (ISO 2859-3)",
    usuario_django=None,
    id_material=None,
    uom_str: str = ""
) -> Any:
    """
    Ejecuta la aprobación inmediata para el inventario cuando la fase 'SKIP_LOT'
    decide SALTAR el lote:
    1. Crea el registro en tblrec_registros con dictamen 'ACEPTADO' y descripción 'SKIPLOT'.
    2. Remueve el lote de ColaInspeccion y MaterialInspec.
    3. Registra auditoría en django_admin_log.
    """
    from reportes.models import RegistroInspeccion
    from listado_inspeccion.models import MaterialInspec, ColaInspeccion

    num_parte = getattr(material_inspec, 'Item', None) or getattr(material_inspec, 'num_parte', None) or partprov.num_parte_id
    proveedor = getattr(material_inspec, 'Supplier', None) or getattr(material_inspec, 'proveedor', None) or partprov.proveedor
    id_mat = id_material or getattr(material_inspec, 'id', None) or getattr(material_inspec, 'material_id_orig', None) or getattr(material_inspec, 'material_id', None) or getattr(material_inspec, 'pk', None)

    # Obtener descripción del catálogo maestro
    catalogo = tblrec_catalogonp.objects.filter(num_parte=num_parte).first()
    desc_componente = catalogo.descripcion if catalogo and catalogo.descripcion else 'N/A'
    lote_val = str(lote_str).strip() if lote_str is not None else ''
    lote_final = (lote_val[:100] if lote_val else '0')

    cant_lote = str(getattr(material_inspec, 'qty', None) or getattr(material_inspec, 'cantidad_confirmada', None) or 0)
    uom_lote = str((uom_str or '').strip() or getattr(material_inspec, 'uom_capturado', None) or getattr(material_inspec, 'UOm', None) or 'Each')
    aql_med = str(getattr(partprov, 'aql_actual_medible', None) or getattr(partprov, 'aql_orig_medible', None) or '1.0')
    aql_vis = str(getattr(partprov, 'aql_actual_visual', None) or getattr(partprov, 'aql_orig_visual', None) or '1.0')
    f_manuf = getattr(material_inspec, 'DateT', None) or getattr(material_inspec, 'Fecha', None) or datetime.now()

    with transaction.atomic():
        nuevo_registro = RegistroInspeccion.objects.create(
            fecha=datetime.now().strftime('%Y-%m-%d'),
            hora_inspeccion=datetime.now().strftime('%H:%M:%S'),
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
        )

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
                    change_message="Aprobación inmediata para inventario por regla de salteo Skip-Lot ISO 2859-3."
                )
            except Exception:
                pass

    return nuevo_registro

