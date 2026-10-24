"""
=============================================================================
MODELOS: LISTADO E INSPECCIÓN FÍSICA AQL C=0 - NIDEC AQL
Tablas físicas: tblrec_materialinspeccion y referencias a adm_numeros
=============================================================================
"""

from django.db import models
from adm_numeros.models import (
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
    herramientas,
    TblrecCatalogonp,
    TblrecPartprov,
    TblrecCaracteristicas,
    tblrec_caracteristicas1,
)


class MaterialInspec(models.Model):
    id = models.AutoField(primary_key=True, db_column='Id_T')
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
        verbose_name = 'Material en Inspección'
        verbose_name_plural = 'Materiales en Inspección'

    def __str__(self):
        return f"{self.Item} - {self.Supplier or 'Sin Proveedor'}"


__all__ = [
    'MaterialInspec',
    'tblrec_catalogonp',
    'tblrec_partprov',
    'tblrec_caracteristicas',
    'herramientas',
    'TblrecCatalogonp',
    'TblrecPartprov',
    'TblrecCaracteristicas',
    'tblrec_caracteristicas1',
]
