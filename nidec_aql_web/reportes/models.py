"""
=============================================================================
MODELOS: REPORTES, HISTORIAL Y TRAZABILIDAD - NIDEC AQL
=============================================================================
Define el modelo RegistroInspeccion mapeado a la tabla histórica física
`tblrec_registros`, donde se almacenan los dictámenes finales (ACEPTADO /
RECHAZADO), métricas AQL/PPM, órdenes de rechazo (OR), desviaciones, SCAR
y autorizaciones de ajuste de dictamen.
=============================================================================
"""

import random
import re
from django.db import models, transaction
from django.db.models import Max


def generar_sub_id():
    """Genera un identificador aleatorio de 6 dígitos (100000-999999) para cada inspección."""
    return random.randint(100000, 999999)


class RegistroInspeccion(models.Model):
    """
    Representa un registro histórico de dictamen de calidad emitido sobre un lote.
    Mapeado a la tabla física `tblrec_registros` (managed = False).
    """
    id_registro = models.AutoField(primary_key=True, db_column='id_registro')
    num_parte = models.CharField(max_length=255, db_column='Num_Parte')
    fecha = models.DateField(db_column='Fecha_Registro')
    hora_inspeccion = models.TimeField(db_column='Fecha_Fin')
    num_or = models.IntegerField(db_column='Num_OR', null=True, blank=True)
    num_desviacion = models.IntegerField(db_column='Num_Desviacion', null=True, blank=True)
    num_scar = models.IntegerField(db_column='Num_sir', null=True, blank=True)
    descripcion = models.CharField(max_length=500, db_column='descripcion', null=True, blank=True)
    inspector = models.CharField(max_length=100, db_column='inspector')
    lote = models.CharField(max_length=100, db_column='lote')
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    componente = models.CharField(max_length=255, db_column='Componente', null=True, blank=True)
    estado = models.CharField(max_length=50, db_column='estado')
    cantidad_lote = models.CharField(max_length=53, db_column='Cantidad_Lote', null=True, blank=True)
    tipo_lote = models.CharField(max_length=50, db_column='Tipo_Lote', null=True, blank=True)
    muestra_medible = models.IntegerField(db_column='Muestra_Medible', null=True, blank=True)
    muestra_visual = models.IntegerField(db_column='Muestra_Visual', null=True, blank=True)
    aql_medible = models.CharField(max_length=53, db_column='Aql_Medible', null=True, blank=True)
    aql_visual = models.CharField(max_length=53, db_column='Aql_visual', null=True, blank=True)
    ppms_medibles = models.CharField(max_length=50, db_column='PPMS_Medibles', null=True, blank=True)
    ppms_totales = models.CharField(max_length=50, db_column='PPMS_Totales', null=True, blank=True)
    fecha_manufactura = models.DateTimeField(db_column='fecha_manufactura', null=True, blank=True)
    planta = models.IntegerField(db_column='Planta', null=True, blank=True)
    sub_id = models.IntegerField(db_column='Sub_Id', null=True, blank=True, default=generar_sub_id)

    class Meta:
        managed = False
        db_table = 'tblrec_registros'
        verbose_name = 'Registro de Inspección'
        verbose_name_plural = 'Registros de Inspección'

    def save(self, *args, **kwargs):
        if not self.sub_id:
            self.sub_id = generar_sub_id()
        super().save(*args, **kwargs)

    @property
    def descripcion_legible(self):
        """
        Retorna la descripción o motivo de forma legible,
        removiendo prefijos técnicos de auditoría como 'Mod:USUARIO '.
        """
        if not self.descripcion:
            return ""
        desc = str(self.descripcion).strip()
        desc_limpia = re.sub(r'^Mod:[^\s]+\s*', '', desc)
        return desc_limpia

    @property
    def autor_modificacion(self):
        """
        Extrae el nombre de usuario autorizador si la descripción contiene el prefijo 'Mod:USUARIO'.
        """
        if not self.descripcion:
            return None
        m = re.match(r'^Mod:([^\s]+)', str(self.descripcion).strip())
        return m.group(1) if m else None

    def __str__(self):
        return f"Inspección #{self.id_registro} - Lote {self.lote} ({self.num_parte}): {self.estado}"


class DetalleInspeccion(models.Model):
    """
    Representa el detalle individual de cada característica inspeccionada en una
    auditoría de calidad. Mapeado a la tabla física `tblrec_inspecciones` (managed = True).
    """
    id_inspeccion = models.AutoField(primary_key=True, db_column='id_inspeccion')
    id_registro = models.IntegerField(db_column='id_registro', db_index=True)
    lote = models.CharField(max_length=100, db_column='lote', db_index=True, blank=True, null=True)
    num_parte = models.CharField(max_length=255, db_column='num_parte', db_index=True, blank=True, null=True)
    proveedor = models.CharField(max_length=150, db_column='proveedor', db_index=True, blank=True, null=True)
    componente = models.IntegerField(db_column='componente', blank=True, null=True)
    caracteristica = models.CharField(max_length=255, db_column='caracteristica', blank=True, null=True)
    lectura = models.FloatField(db_column='lectura', blank=True, null=True)
    intervaloini = models.FloatField(db_column='intervaloini', blank=True, null=True)
    intervalofin = models.FloatField(db_column='intervalofin', blank=True, null=True)
    met_inspeccion = models.CharField(max_length=150, db_column='met_inspeccion', blank=True, null=True)
    estado = models.CharField(max_length=50, db_column='estado', blank=True, null=True)
    fecha_registro = models.DateTimeField(db_column='fecha_registro', db_index=True, blank=True, null=True)
    inspector = models.CharField(max_length=100, db_column='inspector', blank=True, null=True)
    estado_registro = models.CharField(max_length=50, db_column='estado_registro', blank=True, null=True)
    descripcion = models.CharField(max_length=500, db_column='descripcion', blank=True, null=True)

    class Meta:
        managed = True
        db_table = 'tblrec_inspecciones'
        verbose_name = 'Detalle de Inspección'
        verbose_name_plural = 'Detalles de Inspección'
        ordering = ['id_inspeccion']

    def __str__(self):
        return f"Detalle #{self.id_inspeccion} (Reg #{self.id_registro}) - {self.caracteristica or ''}"


class FolioFir001(models.Model):
    """
    Control de folios consecutivos para el formato FIR-001 ("RECHAZADO NO USAR").
    Se inicia a partir del último folio histórico registrado (15474 -> siguiente 15475).
    """
    FOLIO_BASE_HISTORICO = 15474

    folio = models.PositiveIntegerField(unique=True, db_index=True)
    id_registro = models.IntegerField(unique=True, null=True, blank=True, db_index=True)
    num_parte = models.CharField(max_length=255, blank=True, default='')
    lote = models.CharField(max_length=100, blank=True, default='')
    creado_por = models.CharField(max_length=150, blank=True, default='')
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = 'tblrec_fir001_folios'
        verbose_name = 'Folio FIR-001'
        verbose_name_plural = 'Folios FIR-001'
        ordering = ['-folio']

    def __str__(self):
        return f"FIR-001 Folio #{self.folio}"


def obtener_o_previsualizar_folio_fir001(id_registro=None):
    """
    Si el registro ya tiene un folio FIR-001 asignado, retorna `(folio, True)`.
    En caso contrario, previsualiza el siguiente folio consecutivo `(max_actual + 1, False)`
    tomando como base `FolioFir001.FOLIO_BASE_HISTORICO` (15474).
    """
    if id_registro is not None:
        existente = FolioFir001.objects.filter(id_registro=id_registro).first()
        if existente:
            return existente.folio, True

    max_folio = FolioFir001.objects.aggregate(max_f=Max('folio')).get('max_f') or 0
    siguiente = max(FolioFir001.FOLIO_BASE_HISTORICO, max_folio) + 1
    return siguiente, False


def asignar_folio_consecutivo_fir001(id_registro=None, num_parte='', lote='', usuario=''):
    """
    Asigna y persiste de forma atómica el folio consecutivo FIR-001 para un registro.
    Si `id_registro` ya cuenta con un folio asignado, lo reutiliza sin incrementar.
    """
    with transaction.atomic():
        if id_registro is not None:
            existente = FolioFir001.objects.select_for_update().filter(id_registro=id_registro).first()
            if existente:
                return existente.folio

        max_folio = (
            FolioFir001.objects.select_for_update()
            .aggregate(max_f=Max('folio'))
            .get('max_f')
            or 0
        )
        nuevo_folio = max(FolioFir001.FOLIO_BASE_HISTORICO, max_folio) + 1
        FolioFir001.objects.create(
            folio=nuevo_folio,
            id_registro=id_registro,
            num_parte=str(num_parte or '')[:255],
            lote=str(lote or '')[:100],
            creado_por=str(usuario or '')[:150],
        )
        return nuevo_folio


class FolioDuplicadoError(Exception):
    """Excepción lanzada cuando se intenta registrar un folio ya existente."""
    def __init__(self, message, siguiente_disponible=None):
        super().__init__(message)
        self.siguiente_disponible = siguiente_disponible


class ConsecutivoRechazo(models.Model):
    """
    Tabla histórica y operativa de rechazos consecutivos (FIR-001).
    Mapeada a `tblrec_consecutivo_rechazos` en MySQL usando `consecutivo` (folio)
    como llave primaria (ID) para impedir folios repetidos.
    """
    FOLIO_BASE_HISTORICO = 15474

    consecutivo = models.PositiveIntegerField(primary_key=True, db_column='consecutivo')
    numero_parte = models.CharField(max_length=255, db_column='numero_parte', blank=True, default='', db_index=True)
    descripcion = models.CharField(max_length=255, db_column='descripcion', blank=True, default='')
    cantidad = models.CharField(max_length=100, db_column='cantidad', blank=True, default='')
    lote = models.CharField(max_length=100, db_column='lote', blank=True, default='', db_index=True)
    proveedor = models.CharField(max_length=255, db_column='proveedor', blank=True, default='')
    fecha_rechazo = models.CharField(max_length=100, db_column='fecha_rechazo', blank=True, default='')
    defecto = models.TextField(db_column='defecto', blank=True, default='')
    responsable = models.CharField(max_length=150, db_column='responsable', blank=True, default='')

    class Meta:
        managed = True
        db_table = 'tblrec_consecutivo_rechazos'
        verbose_name = 'Consecutivo de Rechazo'
        verbose_name_plural = 'Consecutivos de Rechazos'
        ordering = ['-consecutivo']

    def __str__(self):
        return f"FIR-001 #{self.consecutivo} - {self.numero_parte or 'N/A'} ({self.lote or 'N/A'})"


def obtener_siguiente_consecutivo_rechazo():
    """
    Retorna el siguiente número de folio consecutivo disponible (`MAX(consecutivo) + 1`)
    en `tblrec_consecutivo_rechazos`, tomando 15474 como base mínima histórica.
    """
    max_folio = ConsecutivoRechazo.objects.aggregate(max_f=Max('consecutivo')).get('max_f') or 0
    return max(ConsecutivoRechazo.FOLIO_BASE_HISTORICO, max_folio) + 1


def registrar_consecutivo_rechazo(
    folio=None,
    numero_parte='',
    descripcion='',
    cantidad='',
    lote='',
    proveedor='',
    fecha_rechazo='',
    defecto='',
    responsable='',
):
    """
    Inserta de forma atómica un nuevo rechazo en `tblrec_consecutivo_rechazos`.
    El campo `consecutivo` es la llave primaria (ID); si el folio ya existe,
    lanza `FolioDuplicadoError` para evitar duplicados.
    """
    with transaction.atomic():
        max_folio = (
            ConsecutivoRechazo.objects.select_for_update()
            .aggregate(max_f=Max('consecutivo'))
            .get('max_f')
            or 0
        )
        siguiente_disponible = max(ConsecutivoRechazo.FOLIO_BASE_HISTORICO, max_folio) + 1

        if folio is None or str(folio).strip() == '':
            folio_int = siguiente_disponible
        else:
            folio_str = str(folio).strip()
            if not folio_str.isdigit() or int(folio_str) <= 0:
                raise ValueError('El número de folio debe ser un entero positivo válido.')
            folio_int = int(folio_str)

        if ConsecutivoRechazo.objects.select_for_update().filter(consecutivo=folio_int).exists():
            raise FolioDuplicadoError(
                f'El folio #{folio_int} ya existe en el consecutivo de rechazos. '
                f'Indique un folio diferente (siguiente disponible: {siguiente_disponible}).',
                siguiente_disponible=siguiente_disponible,
            )

        return ConsecutivoRechazo.objects.create(
            consecutivo=folio_int,
            numero_parte=str(numero_parte or '')[:255],
            descripcion=str(descripcion or '')[:255],
            cantidad=str(cantidad or '')[:100],
            lote=str(lote or '')[:100],
            proveedor=str(proveedor or '')[:255],
            fecha_rechazo=str(fecha_rechazo or '')[:100],
            defecto=str(defecto or ''),
            responsable=str(responsable or '')[:150],
        )
