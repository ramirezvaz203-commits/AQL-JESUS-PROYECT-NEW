from django.db import models

# Create your models here.
class Histrecibos(models.Model):
 Item = models.CharField(max_length=100, db_column='Item')

 class Meta:
     managed = False
     db_table = 'Almacen.tblrec_Histrecibos'