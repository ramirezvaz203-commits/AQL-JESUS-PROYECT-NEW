from django.db import models
from tkinter import NO

from django.db import models

# Create your models here.
class caracteristicas(models.Model):
    id = models.AutoField(primary_key=True, db_column='id_parte')  # ajusta al campo real
    num_parte = models.CharField(max_length=100, db_column='Numero_Parte')
    caracteristica = models.CharField(max_length=100, db_column='caracteristica')
    mas = models.FloatField(db_column='mas', null=True, blank=True)
    menos = models.FloatField(db_column='menos', null=True, blank=True)
    met_inspeccion = models.CharField(max_length=100, db_column='met_inspeccion', null=True, blank=True)
    categoria = models.CharField(max_length=100, db_column='categoria')

    class Meta:
        managed = False
        db_table = '[dbo].[tblRec_caracteristicas]'
        db_table_comment = None

class PartProv(models.Model):
    num_parte = models.CharField(primary_key=True, max_length=100, db_column='Num_parte')
    proveedor = models.CharField(max_length=100, db_column='proveedor')
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', null=True, blank=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', null=True, blank=True)
    aql_original_medible = models.FloatField(db_column='Aql_orig_Medible', null=True, blank=True)
    aql_original_visual = models.FloatField(db_column='Aql_orig_Visual', null=True, blank=True)

    class Meta:
        managed = False
        db_table = '[almacen].[tblrec_partprov]'

from django.db import models

class DescripcionComponente(models.Model):
    # Django requiere estrictamente una primary_key; se asigna al número de parte.
    num_parte = models.CharField(max_length=50, primary_key=True, db_column='Num_Parte')
    descripcion = models.CharField(max_length=150, db_column='descripcion', null=True, blank=True)
    num_eco = models.IntegerField(db_column='Num_eco', null=True, blank=True)
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    fecha_registro = models.DateTimeField(db_column='fecha_registro', null=True, blank=True)

    class Meta:
        managed = False
        db_table = '[dbo].[tblRec_Numpartes]'

class ReporteGeneralInspeccion(models.Model):
    # Django requiere estrictamente una primary_key; se asigna al número de parte.
    num_parte = models.CharField(primary_key=True, max_length=50, db_column='Numero_Parte')
    caracteristica = models.CharField(max_length=100, db_column='caracteristica', null=True, blank=True)
    mas = models.CharField(max_length=50, db_column='mas', null=True, blank=True)
    menos = models.CharField(max_length=50, db_column='menos', null=True, blank=True)
    met_inspeccion = models.CharField(max_length=100, db_column='met_inspeccion', null=True, blank=True)
    categoria = models.CharField(max_length=50, db_column='categoria', null=True, blank=True)
    descripcion = models.CharField(max_length=150, db_column='descripcion', null=True, blank=True)
    num_eco = models.IntegerField(db_column='Num_eco', null=True, blank=True)
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', null=True, blank=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', null=True, blank=True)

    class Meta:
        managed = False
        db_table = '[dbo].[vw_ReporteGeneralInspeccion]'