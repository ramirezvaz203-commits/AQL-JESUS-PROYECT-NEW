"""
=============================================================================
MODELOS: REPORTES, HISTORIAL Y TRAZABILIDAD - NIDEC AQL
Tabla física: tblrec_registros
=============================================================================
"""

from django.db import models


class RegistroInspeccion(models.Model):
    id_registro = models.AutoField(primary_key=True, db_column='id_registro')
    num_parte = models.CharField(max_length=255, db_column='Num_Parte')
    fecha = models.DateField(db_column='Fecha_Registro')
    hora_inspeccion = models.TimeField(db_column='Fecha_Fin')
    num_or = models.IntegerField(db_column='Num_OR', null=True, blank=True)
    num_desviacion = models.IntegerField(db_column='Num_Desviacion', null=True, blank=True)
    num_scar = models.IntegerField(db_column='Num_sir', null=True, blank=True)
    descripcion = models.CharField(max_length=50, db_column='descripcion', null=True, blank=True)
    inspector = models.CharField(max_length=100, db_column='inspector')
    lote = models.CharField(max_length=100, db_column='lote')
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    componente = models.CharField(max_length=255, db_column='Componente', null=True, blank=True)
    estado = models.CharField(max_length=50, db_column='estado')
    cantidad_lote = models.CharField(max_length=53, db_column='Cantidad_Lote', null=True, blank=True)
    muestra_medible = models.IntegerField(db_column='Muestra_Medible', null=True, blank=True)
    muestra_visual = models.IntegerField(db_column='Muestra_Visual', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'tblrec_registros'
        verbose_name = 'Registro de Inspección'
        verbose_name_plural = 'Registros de Inspección'

    def __str__(self):
        return f"Inspección #{self.id_registro} - Lote {self.lote} ({self.num_parte}): {self.estado}"
