from django.db import models

# Create your models here.
class MaterialInspec(models.Model):
    id = models.AutoField(primary_key=True, db_column='Id_T')  # ajusta al campo real
    Item = models.CharField(max_length=100, db_column='Item')
    Prioridad = models.IntegerField(db_column='Prioridad', null=True, blank=True)
    DateT = models.DateTimeField(db_column='DateT', null=True, blank=True)
    qty = models.IntegerField(db_column='Quantity', null=True, blank=True)
    Supplier = models.CharField(max_length=100, db_column='Supplier', null=True, blank=True)
    UOm = models.CharField(max_length=50, db_column='UOM', null=True, blank=True)
    s_transaction = models.CharField(max_length=20, db_column='STransaction', null=True, blank=True)
    tipo = models.IntegerField(db_column='Tipo', null=True, blank=True)
    fecha = models.DateTimeField(db_column='Fecha', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'tblrec_materialinspeccion'
        db_table_comment = None