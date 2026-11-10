"""
=============================================================================
MODELOS: LISTADO E INSPECCIÓN FÍSICA AQL C=0 - NIDEC AQL
=============================================================================
Define los modelos operativos de cola de materiales:
1. MaterialInspec (`tblrec_materialinspeccion`): Lotes recibidos en almacén
   pendientes de confirmación y asignación.
2. ColaInspeccion (`tblrec_colainspeccion`): Cola compartida multi-terminal
   en base de datos para trazabilidad de avance en tiempo real e independencia
   de sesión.
Reexporta las referencias de `adm_numeros.models` requeridas por las vistas.
=============================================================================
"""

from django.db import models
from adm_numeros.models import (
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
)


class MaterialInspec(models.Model):
    """
    Representa un lote de material activo en la cola operativa de almacén.
    Mapeado a la tabla física `tblrec_materialinspeccion` (managed = False).
    - Prioridad: 1 = Urgente, 2 = Normal.
    - tipo: 10 = Reynosa, 20 = Embraco Monterrey.
    """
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


class ColaInspeccion(models.Model):
    """
    Modelo de persistencia centralizada para la cola de inspección AQL C=0.
    Reemplaza el almacenamiento volátil de sesión para garantizar que el estado
    sea compartido entre todas las terminales y sesiones de usuario.
    Mapeado a la tabla física `tblrec_colainspeccion` (managed = True).
    """
    id_cola = models.AutoField(primary_key=True, db_column='id_cola')
    material = models.ForeignKey(
        MaterialInspec,
        on_delete=models.CASCADE,
        related_name='cola_inspeccion',
        db_column='id_material',
        db_constraint=False,
        null=True,
        blank=True
    )
    material_id_orig = models.IntegerField(db_column='material_id_orig', null=True, blank=True, db_index=True)
    num_parte = models.CharField(max_length=100, db_column='num_parte', db_index=True)
    id_subitem = models.IntegerField(db_column='id_subitem', null=True, blank=True)
    fecha_auditor = models.CharField(max_length=50, db_column='fecha_auditor', null=True, blank=True)
    cantidad_confirmada = models.IntegerField(db_column='cantidad_confirmada', default=0)
    auditor = models.CharField(max_length=100, db_column='auditor', null=True, blank=True)

    ESTADOS = [
        ('PENDIENTE', 'Pendiente de Inspección'),
        ('EN_PROCESO', 'En Proceso de Inspección'),
        ('CONCLUIDO', 'Inspección Concluida'),
    ]
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PENDIENTE', db_column='estado')

    # Datos de avance de inspección física (persistidos en BD)
    malos_medibles = models.IntegerField(default=0, db_column='malos_medibles')
    malos_visuales = models.IntegerField(default=0, db_column='malos_visuales')
    total_defectos = models.IntegerField(default=0, db_column='total_defectos')
    caracteristicas_evaluadas = models.JSONField(default=list, blank=True, db_column='caracteristicas_evaluadas')
    lecturas_detalle = models.JSONField(default=list, blank=True, null=True, db_column='lecturas_detalle')
    lote_capturado = models.CharField(max_length=100, blank=True, null=True, db_column='lote_capturado')
    uom_capturado = models.CharField(max_length=50, blank=True, null=True, db_column='uom_capturado')
    dictamen_concluido = models.BooleanField(default=False, db_column='dictamen_concluido')
    veredicto = models.CharField(max_length=50, blank=True, null=True, db_column='veredicto')

    fecha_registro = models.DateTimeField(auto_now_add=True, db_column='fecha_registro')
    fecha_modificacion = models.DateTimeField(auto_now=True, db_column='fecha_modificacion')

    class Meta:
        managed = True
        db_table = 'tblrec_colainspeccion'
        verbose_name = 'Cola de Inspección'
        verbose_name_plural = 'Colas de Inspección'
        ordering = ['-fecha_registro']

    def __str__(self):
        return f"Cola #{self.id_cola} - {self.num_parte} ({self.estado})"


__all__ = [
    'MaterialInspec',
    'ColaInspeccion',
    'tblrec_catalogonp',
    'tblrec_partprov',
    'tblrec_caracteristicas',
]
