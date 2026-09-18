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