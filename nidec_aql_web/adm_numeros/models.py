"""
=============================================================================
MODELOS: ADMINISTRACIÓN DE NÚMEROS DE PARTE - NIDEC AQL
Tablas físicas: tblrec_catalogonp, tblrec_partprov, tblrec_caracteristicas, tbl_herramientas
=============================================================================
"""

from django.db import models


class tblrec_catalogonp(models.Model):
    num_parte = models.CharField(primary_key=True, max_length=50, db_column='Num_Parte')
    descripcion = models.CharField(max_length=50, db_column='Descripcion', blank=True, null=True)
    num_eco = models.IntegerField(db_column='Num_ECO', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblrec_catalogonp'
        verbose_name = 'Catálogo de Número de Parte'
        verbose_name_plural = 'Catálogo de Números de Parte'

    def __str__(self):
        return f"{self.num_parte} - {self.descripcion or ''}".strip()


class tblrec_partprov(models.Model):
    id_partprov = models.AutoField(primary_key=True, db_column='id_partprov')
    num_parte = models.ForeignKey(
        tblrec_catalogonp,
        on_delete=models.DO_NOTHING,
        db_column='Num_parte',
        related_name='proveedores'
    )
    proveedor = models.CharField(max_length=150, db_column='proveedor')
    aql_orig_medible = models.FloatField(db_column='Aql_orig_Medible', blank=True, null=True)
    aql_orig_visual = models.FloatField(db_column='Aql_orig_Visual', blank=True, null=True)
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', blank=True, null=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', blank=True, null=True)
    skiplot_habilitado = models.BooleanField(db_column='skiplot_habilitado', default=False, blank=True, null=True)
    meta_lotes = models.IntegerField(db_column='meta_lotes', default=5, blank=True, null=True)
    lotes_saltar = models.IntegerField(db_column='lotes_saltar', default=3, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblrec_partprov'
        unique_together = (('num_parte', 'proveedor'),)
        verbose_name = 'Parte y Proveedor'
        verbose_name_plural = 'Partes y Proveedores'

    def __str__(self):
        return f"{self.num_parte_id} - {self.proveedor}"


class tblrec_caracteristicas(models.Model):
    id_caracteristica = models.AutoField(primary_key=True, db_column='id_caracteristica')
    num_parte = models.ForeignKey(
        tblrec_catalogonp,
        on_delete=models.DO_NOTHING,
        db_column='Numero_Parte',
        related_name='caracteristicas'
    )
    caracteristica = models.CharField(max_length=100, db_column='caracteristica', blank=True, null=True)
    mas = models.FloatField(db_column='mas', blank=True, null=True)
    menos = models.FloatField(db_column='menos', blank=True, null=True)
    met_inspeccion = models.CharField(max_length=100, db_column='met_inspeccion', blank=True, null=True)
    categoria = models.CharField(max_length=50, db_column='categoria', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblrec_caracteristicas'
        verbose_name = 'Característica de Inspección'
        verbose_name_plural = 'Características de Inspección'

    def __str__(self):
        return f"{self.num_parte_id}: {self.caracteristica or 'Sin especificación'}"

    @property
    def id_parte(self):
        """Compatibilidad con plantillas y código previo que referencian id_parte."""
        return self.id_caracteristica


class herramientas(models.Model): 
    id_herramienta = models.AutoField(primary_key=True, db_column='id')
    descripcion = models.CharField(max_length=100, db_column='descripcion', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tbl_herramientas'
        verbose_name = 'Herramienta'
        verbose_name_plural = 'Herramientas'

    def __str__(self):
        return self.descripcion or str(self.id_herramienta)


# Aliases para retrocompatibilidad
TblrecCatalogonp = tblrec_catalogonp
TblrecPartprov = tblrec_partprov
TblrecCaracteristicas = tblrec_caracteristicas
tblrec_caracteristicas1 = tblrec_caracteristicas
TblrecCaracteristicas1 = tblrec_caracteristicas
