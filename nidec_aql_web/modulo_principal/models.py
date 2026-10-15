from django.db import models

class caracteristicas(models.Model):
    id_parte = models.AutoField(primary_key=True, db_column='id_parte')
    num_parte = models.CharField(max_length=100, db_column='Numero_Parte', null=True, blank=True)
    caracteristica = models.CharField(max_length=100, db_column='caracteristica', null=True, blank=True)
    mas = models.CharField(max_length=50, db_column='mas', null=True, blank=True)
    menos = models.CharField(max_length=50, db_column='menos', null=True, blank=True)
    met_inspeccion = models.CharField(max_length=100, db_column='met_inspeccion', null=True, blank=True)
    categoria = models.CharField(max_length=100, db_column='categoria', null=True, blank=True)
    descripcion = models.CharField(max_length=150, db_column='descripcion', null=True, blank=True)
    num_eco = models.IntegerField(db_column='Num_eco', null=True, blank=True)
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', null=True, blank=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', null=True, blank=True)
    skip_lot_habilitado = models.BooleanField(db_column='skip_lot_habilitado', default=False, null=True, blank=True)
    meta_lotes = models.IntegerField(db_column='meta_lotes', null=True, blank=True)
    lotes_saltar = models.IntegerField(db_column='lotes_saltar', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'tblrec_caracteristicas'

class herramientas(models.Model): 
     
    id_herramienta = models.AutoField(primary_key=True, db_column='id')
    descripcion = models.CharField(max_length=100, db_column='descripcion', null=True, blank=True)


    class Meta:
        managed = False
        db_table = 'tbl_herramientas'  