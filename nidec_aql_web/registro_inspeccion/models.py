from django.db import models

class RegistroInspeccion(models.Model):
    # Asumiendo que la tabla tiene una llave primaria autoincremental
    id_registro = models.AutoField(primary_key=True, db_column='id_registro') 
    num_parte = models.CharField(max_length=100, db_column='Num_Parte')
    fecha = models.DateField(db_column='Fecha_Registro')
    hora_inspeccion = models.TimeField(db_column='Fecha_Fin')
    num_or = models.CharField(max_length=100, db_column='Num_OR', null=True, blank=True)
    num_desviacion = models.CharField(max_length=100, db_column='Num_Desviacion', null=True, blank=True)
    num_scar = models.CharField(max_length=100, db_column='Num_SCAR', null=True, blank=True)
    descripcion = models.CharField(max_length=200, db_column='descripcion') # Indica si es SKIPLOT o si no aplica
    inspector = models.CharField(max_length=100, db_column='inspector')
    lote = models.CharField(max_length=100, db_column='lote')
    proveedor = models.CharField(max_length=150, db_column='proveedor', null=True, blank=True)
    componente = models.CharField(max_length=50, db_column='Componente')
    rechazos = models.IntegerField(db_column='rechazos', default=0)
    estado = models.CharField(max_length=50, db_column='estado')
    

    class Meta:
        managed = False # False indica que Django solo leerá/escribirá, pero la tabla ya debe existir en SQL Server
        db_table = '[almacen].[tblrec_registros]' # Ajusta si tu esquema en SQL Server usa corchetes, ej: '[almacen].[tblrec_registros]'
