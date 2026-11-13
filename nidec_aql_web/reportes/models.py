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

import re
from django.db import models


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

    class Meta:
        managed = False
        db_table = 'tblrec_registros'
        verbose_name = 'Registro de Inspección'
        verbose_name_plural = 'Registros de Inspección'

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
