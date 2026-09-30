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
        db_table = 'tblRec_caracteristicas'
        db_table_comment = None

class PartProv(models.Model):
    num_parte = models.CharField(primary_key=True, max_length=100, db_column='Num_parte')
    proveedor = models.CharField(max_length=100, db_column='proveedor')
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', null=True, blank=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', null=True, blank=True)

    class Meta:
        managed = False
        db_table = '[almacen].[tblrec_partprov]'
