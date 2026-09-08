from tkinter import NO

from django.db import models

# Create your models here.
class Histrecibos(models.Model):
    id = models.AutoField(primary_key=True, db_column='IdRecibo')  # ajusta al campo real
    Item = models.CharField(max_length=100, db_column='Item')

    class Meta:
        managed = False
        db_table = 'tblrec_Histrecibos'
        db_table_comment = None