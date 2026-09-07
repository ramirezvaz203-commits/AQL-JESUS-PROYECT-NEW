
# Create your models here.
from django.db import models

class UsuarioAQL(models.Model):
    # Mapeo exacto a tu tabla existente en SQL Server
    uNum = models.CharField(max_length=50, primary_key=True, db_column='uNum')
    uEMD = models.CharField(max_length=50, db_column='uEMD', null=True)
    uPass = models.CharField(max_length=50, db_column='uPass')
    uName = models.CharField(max_length=100, db_column='uName')

    class Meta:
        managed = False # Le indica a Django que no intente crear esta tabla, ya existe
        db_table = '[Almacen].[tbl_usuarios]'