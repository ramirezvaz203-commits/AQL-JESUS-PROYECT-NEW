"""
=============================================================================
MODELOS: RECEPCIÓN DE MATERIALES (ALMACÉN) - NIDEC AQL
=============================================================================
Define el modelo histórico de respaldo (HistRecibos) mapeado a la tabla
física `tblrec_histrecibos`, donde se persisten los datos crudos importados
desde los reportes Excel de almacén antes de inyectarse en la cola operativa
de inspección (MaterialInspec y ColaInspeccion).
=============================================================================
"""

from django.db import models


class HistRecibos(models.Model):
    """
    Modelo de respaldo histórico para registrar la información cruda
    importada directamente de los archivos Excel del almacén.
    Mapeado a la tabla física `tblrec_histrecibos` (managed = False).
    """
    id_material = models.AutoField(primary_key=True, db_column='id_material')
    transaction = models.CharField(max_length=255, db_column='Transaction', null=True, blank=True)
    date = models.DateTimeField(db_column='Date', null=True, blank=True)
    receipt = models.FloatField(db_column='Receipt', null=True, blank=True)
    uom = models.CharField(max_length=255, db_column='UOM', null=True, blank=True)
    item = models.CharField(max_length=255, db_column='Item', null=True, blank=True)
    quantity = models.FloatField(db_column='Quantity', null=True, blank=True)
    bill_of_lading = models.CharField(max_length=10, db_column='Bill of lading', null=True, blank=True)
    packing_slip = models.CharField(max_length=255, db_column='Packing Slip', null=True, blank=True)
    order = models.FloatField(db_column='Order', null=True, blank=True)
    rel = models.CharField(max_length=255, db_column='Rel', null=True, blank=True)
    line = models.FloatField(db_column='Line', null=True, blank=True)
    ship = models.CharField(max_length=255, db_column='Ship', null=True, blank=True)
    supplier = models.CharField(max_length=255, db_column='Supplier', null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'tblrec_histrecibos'
        verbose_name = 'Histórico de Recibo'
        verbose_name_plural = 'Histórico de Recibos'

    def __str__(self):
        return f"{self.item} - {self.supplier} ({self.quantity})"
