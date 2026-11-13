"""
=============================================================================
MODELOS: ADMINISTRACIÓN DE NÚMEROS DE PARTE - NIDEC AQL
Tablas físicas: tblrec_catalogonp, tblrec_partprov, tblrec_caracteristicas, tbl_herramientas
=============================================================================
"""

import re
from django.db import models


class tblrec_catalogonp(models.Model):
    """
    Catálogo Maestro de Números de Parte (`tblrec_catalogonp`).
    Almacena la clave primaria del componente (`Num_Parte`), su descripción general
    y el número de cambio de ingeniería (`Num_ECO`).
    """
    num_parte = models.CharField(primary_key=True, max_length=50, db_column='Num_Parte')
    descripcion = models.CharField(max_length=50, db_column='Descripcion', blank=True, null=True)
    num_eco = models.IntegerField(db_column='Num_ECO', blank=True, null=True)
    alerta_calidad = models.BooleanField(db_column='alerta_calidad', default=False, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblrec_catalogonp'
        verbose_name = 'Catálogo de Número de Parte'
        verbose_name_plural = 'Catálogo de Números de Parte'

    def __str__(self):
        return f"{self.num_parte} - {self.descripcion or ''}".strip()


class tblrec_partprov(models.Model):
    """
    Asociación Parte-Proveedor (`tblrec_partprov`).
    Define para cada par (Número de Parte, Proveedor):
    - Niveles AQL originales y actuales (Medible y Visual) bajo norma Militar C=0.
    - Reglas, umbrales dinámicos y contadores de racha del motor Skip-Lot (ISO 2859-3).
    """
    id_partprov = models.AutoField(primary_key=True, db_column='id_partprov')
    num_parte = models.ForeignKey(
        tblrec_catalogonp,
        on_delete=models.DO_NOTHING,
        db_column='Num_parte',
        related_name='proveedores'
    )
    proveedor = models.CharField(max_length=150, db_column='proveedor')
    aql_orig_medible = models.FloatField(db_column='Aql_orig_Medible', blank=True, null=True)
    aql_orig_visual = models.FloatField(db_column='Aql_orig_Visual', blank=True, null=True)
    aql_actual_medible = models.FloatField(db_column='Aql_Actual_Medible', blank=True, null=True)
    aql_actual_visual = models.FloatField(db_column='Aql_Actual_Visual', blank=True, null=True)

    # =========================================================================
    # CAMPOS PREEXISTENTES / LEGACY (REGLA DE ORO: INTACTOS)
    # Conservados íntegramente para retrocompatibilidad con BD e historial.
    # =========================================================================
    skiplot_habilitado = models.BooleanField(db_column='skiplot_habilitado', default=False, blank=True, null=True)
    meta_lotes = models.IntegerField(db_column='meta_lotes', default=5, blank=True, null=True)
    lotes_saltar = models.IntegerField(db_column='lotes_saltar', default=3, blank=True, null=True)
    frecuencia_auditoria = models.DecimalField(max_digits=5, decimal_places=2, db_column='frecuencia_auditoria', default=0.20, blank=True, null=True)

    # =========================================================================
    # CAMPOS DE CONFIGURACIÓN DINÁMICOS ISO 2859-3 (MODIFICABLES POR EL SUPERVISOR)
    # =========================================================================
    skip_lot_habilitado = models.BooleanField(
        db_column='skip_lot_habilitado',
        default=False,
        blank=True,
        null=True,
        help_text='Casilla maestra. Si es False, el material se comporta como crítico o nuevo y fuerza inspección lote a lote, ignorando rachas.'
    )
    frecuencia_auditoria_limite = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=0.2000,
        db_column='frecuencia_auditoria_limite',
        blank=True,
        null=True,
        help_text='Nivel máximo de frecuencia de salteo configurado por el supervisor (ej. 0.20 para inspeccionar al azar el 20% de los lotes).'
    )
    meta_lotes_aprobados = models.IntegerField(
        default=10,
        db_column='meta_lotes_aprobados',
        blank=True,
        null=True,
        help_text='Meta de lotes consecutivos aprobados configurada para activar la fase de salteo.'
    )
    meta_piezas_acumuladas = models.IntegerField(
        default=100,
        db_column='meta_piezas_acumuladas',
        blank=True,
        null=True,
        help_text='Meta de piezas físicas acumuladas y aprobadas configurada para activar la fase de salteo.'
    )
    alerta_calidad = models.BooleanField(
        db_column='alerta_calidad',
        default=False,
        blank=True,
        null=True,
        help_text='Casilla de Alerta de Calidad. Si está activa, muestra una marca roja de advertencia en cola de prioridades e inspección.'
    )

    # =========================================================================
    # CAMPOS DE CONTROL TÉCNICO (VARIABLES DE ESTADO Y CONTADORES)
    # =========================================================================
    ESTADOS_SKIPLOT = [
        ('CALIFICANDO', 'Fase inicial de evaluación lote a lote. Estado por defecto'),
        ('SKIP_LOT', 'Fase de salteo probabilístico activa'),
        ('INTERRUMPIDO', 'Fase de penalización automática por falla en auditoría'),
    ]
    estado_skiplot = models.CharField(
        max_length=20,
        choices=ESTADOS_SKIPLOT,
        default='CALIFICANDO',
        db_column='estado_skiplot',
        blank=True,
        null=True,
        help_text='Fase operativa actual evaluada autónomamente por el sistema (CALIFICANDO, SKIP_LOT, INTERRUMPIDO).'
    )
    lotes_consecutivos_aprobados = models.IntegerField(
        default=0,
        db_column='lotes_consecutivos_aprobados',
        blank=True,
        null=True,
        help_text='Contador de racha que inicia en 0.'
    )
    muestras_acumuladas_visual = models.IntegerField(
        default=0,
        db_column='muestras_acumuladas_visual',
        blank=True,
        null=True,
        help_text='Contador acumulativo de la cantidad total de piezas físicas auditadas y aprobadas.'
    )

    class Meta:
        managed = False
        db_table = 'tblrec_partprov'
        unique_together = (('num_parte', 'proveedor'),)
        verbose_name = 'Parte y Proveedor'
        verbose_name_plural = 'Partes y Proveedores'

    def __str__(self):
        return f"{self.num_parte_id} - {self.proveedor} ({self.estado_skiplot or 'CALIFICANDO'})"

    def save(self, *args, **kwargs):
        # Sincronización bidireccional segura con columnas legacy para evitar desajustes
        if self.skip_lot_habilitado is not None:
            self.skiplot_habilitado = bool(self.skip_lot_habilitado)
        elif self.skiplot_habilitado is not None:
            self.skip_lot_habilitado = bool(self.skiplot_habilitado)

        if self.meta_lotes_aprobados is not None:
            self.meta_lotes = self.meta_lotes_aprobados

        if self.frecuencia_auditoria_limite is not None:
            self.frecuencia_auditoria = self.frecuencia_auditoria_limite

        super().save(*args, **kwargs)


class tblrec_caracteristicas(models.Model):
    """
    Especificaciones Dimensionales y Visuales por Número de Parte (`tblrec_caracteristicas`).
    Registra cada cota o atributo a inspeccionar, sus tolerancias bilateral/unilateral (`mas`, `menos`),
    el instrumento o método de medición (`met_inspeccion`) y su categoría (`MEDIBLE` o `VISUAL`).
    """
    id_caracteristica = models.AutoField(primary_key=True, db_column='id_caracteristica')
    num_parte = models.ForeignKey(
        tblrec_catalogonp,
        on_delete=models.DO_NOTHING,
        db_column='Numero_Parte',
        related_name='caracteristicas'
    )
    caracteristica = models.CharField(max_length=100, db_column='caracteristica', blank=True, null=True)
    mas = models.FloatField(db_column='mas', blank=True, null=True)
    menos = models.FloatField(db_column='menos', blank=True, null=True)
    met_inspeccion = models.CharField(max_length=100, db_column='met_inspeccion', blank=True, null=True)
    categoria = models.CharField(max_length=50, db_column='categoria', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblrec_caracteristicas'
        verbose_name = 'Característica de Inspección'
        verbose_name_plural = 'Características de Inspección'

    def __str__(self):
        return f"{self.num_parte_id}: {self.caracteristica or 'Sin especificación'}"

    @property
    def id_parte(self):
        """Compatibilidad con plantillas y código previo que referencian id_parte."""
        return self.id_caracteristica

    @property
    def valor_nominal(self) -> float:
        """
        Extrae el valor nominal numérico de la columna 'caracteristica'.
        Soporta tanto números puros ('77.42') como valores con unidad o sufijo ('107.2 MM', '45°', '.158 REF.').
        Si no inicia con un número (ej. 'MAX. TIR RADIAL'), retorna 0.0.
        """
        texto = (self.caracteristica or '').strip()
        if not texto:
            return 0.0
        try:
            return float(texto)
        except (ValueError, TypeError):
            match = re.match(r'^([-+]?(?:\d+\.?\d*|\.\d+))', texto)
            if match:
                try:
                    return float(match.group(1))
                except (ValueError, TypeError):
                    return 0.0
            return 0.0

    @property
    def limite_min(self) -> float:
        """Límite Inferior de Especificación (LIE)."""
        if self.menos is None and self.mas is not None:
            # Rango/Intervalo directo [inferior, superior] donde 'menos' está vacío
            return round(self.valor_nominal, 6)
        tol_menos = abs(float(self.menos)) if self.menos is not None else 0.0
        return round(self.valor_nominal - tol_menos, 6)

    @property
    def limite_max(self) -> float:
        """Límite Superior de Especificación (LSE)."""
        if self.menos is None and self.mas is not None:
            # Rango/Intervalo directo: 'mas' contiene el límite superior directo
            try:
                return round(float(self.mas), 6)
            except (ValueError, TypeError):
                return self.valor_nominal
        tol_mas = abs(float(self.mas)) if self.mas is not None else 0.0
        return round(self.valor_nominal + tol_mas, 6)

    @property
    def texto_display(self) -> str:
        """
        Formato de visualización ordenado según las columnas:
        Caracteristica +mas -menos.
        Si 'menos' es NULL o vacío, se deja en blanco (omite).
        """
        if (self.categoria or '').upper() == 'MEDIBLE':
            partes = [str(self.caracteristica or '').strip()]
            if self.mas is not None:
                m_str = f"{self.mas:.6f}".rstrip('0').rstrip('.')
                partes.append(f"+{m_str if m_str else '0'}")
            if self.menos is not None:
                men_str = f"{self.menos:.6f}".rstrip('0').rstrip('.')
                partes.append(f"-{men_str if men_str else '0'}")
            return " ".join(partes)
        return str(self.caracteristica or '').strip()


class herramientas(models.Model):
    """
    Catálogo Maestro de Herramientas e Instrumentos de Medición (`tbl_herramientas`).
    Alimenta las listas desplegables de métodos de inspección, gestiona el stock
    físico disponible en el área de Inspección Recibos (`cantidad_disponible`)
    y almacena la información de calibración (Gage NID, estado, fechas, tipo y condición).
    """
    id_herramienta = models.AutoField(primary_key=True, db_column='id')
    gage_nid = models.CharField(max_length=100, db_column='gage_nid', blank=True, null=True)
    descripcion = models.CharField(max_length=150, db_column='descripcion', blank=True, null=True)
    estado_cal = models.CharField(max_length=50, db_column='estado_cal', blank=True, null=True)
    ultima_cal = models.DateField(db_column='ultima_cal', blank=True, null=True)
    proxima_cal = models.DateField(db_column='proxima_cal', blank=True, null=True)
    tipo_cal = models.CharField(max_length=50, db_column='tipo_cal', blank=True, null=True)
    condicion = models.CharField(max_length=50, db_column='condicion', blank=True, null=True)
    cantidad_disponible = models.IntegerField(db_column='cantidad_disponible', default=1, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tbl_herramientas'
        verbose_name = 'Herramienta'
        verbose_name_plural = 'Herramientas'

    def __str__(self):
        return self.descripcion or str(self.id_herramienta)
