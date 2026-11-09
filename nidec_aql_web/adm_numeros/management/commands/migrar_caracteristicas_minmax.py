"""
Management command: migrar_caracteristicas_minmax
Actualiza masivamente en tblrec_caracteristicas las cotas de tipo intervalo (Max-Min)
donde 'caracteristica' (límite inferior) es menor a 'mas' (límite superior),
dejando la columna 'menos' en NULL (None), según las especificaciones del usuario
y el archivo CSV base proporcionado.
"""

import os
import re
import csv
from django.core.management.base import BaseCommand
from django.db import transaction
from adm_numeros.models import tblrec_caracteristicas

DEFAULT_CSV_PATH = r"C:\Users\NMC129D\.gemini\antigravity\brain\545e672b-2b92-403d-8606-ca3b6529d84c\.user_uploaded\media_1794248676890_84019ddf.csv"

def parse_num(val):
    """Extrae el valor numérico flotante inicial de un texto o número."""
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    try:
        return float(val_str)
    except ValueError:
        m = re.match(r'^([-+]?(?:\d+\.?\d*|\.\d+))', val_str)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                return None
    return None


class Command(BaseCommand):
    help = "Actualiza masivamente tblrec_caracteristicas fijando 'menos' a NULL para registros min-max identificados en el CSV base."

    def add_arguments(self, parser):
        parser.add_argument(
            '--csv',
            type=str,
            default=DEFAULT_CSV_PATH,
            help='Ruta absoluta o relativa al archivo CSV con los datos a cambiar'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Ejecuta la validación y mapeo sin persistir cambios en la BD'
        )

    def handle(self, *args, **options):
        csv_path = options['csv']
        dry_run = options['dry_run']

        if not os.path.exists(csv_path):
            self.stderr.write(self.style.ERROR(f"No se encontró el archivo CSV en: {csv_path}"))
            return

        self.stdout.write(self.style.SUCCESS(f"Leyendo CSV base desde: {csv_path}"))
        if dry_run:
            self.stdout.write(self.style.WARNING("MODO DRY-RUN ACTIVADO: No se aplicarán cambios a la base de datos."))

        with open(csv_path, 'r', encoding='utf-8-sig', errors='replace') as f:
            reader = csv.reader(f)
            rows = list(reader)

        total_csv_rows = len(rows)
        self.stdout.write(f"Total de filas leídas del CSV: {total_csv_rows}")

        # Filtrar candidatos en el CSV donde caracteristica < mas
        csv_candidates = []
        for row in rows:
            if len(row) < 3:
                continue
            np_str = row[0].strip()
            c_str = row[1].strip()
            m_str = row[2].strip()

            c_val = parse_num(c_str)
            m_val = parse_num(m_str)

            if c_val is not None and m_val is not None and c_val < m_val:
                csv_candidates.append({
                    'num_parte': np_str.upper(),
                    'c_val': round(c_val, 6),
                    'm_val': round(m_val, 6),
                    'caracteristica_raw': c_str,
                    'mas_raw': m_str,
                })

        self.stdout.write(f"Registros en CSV que cumplen criterio (caracteristica < mas): {len(csv_candidates)}")

        # Indexar registros candidatos del CSV por (num_parte, c_val, m_val)
        csv_lookup = set((c['num_parte'], c['c_val'], c['m_val']) for c in csv_candidates)
        partes_en_csv = set(c['num_parte'] for c in csv_candidates)

        # Consultar la BD para los números de parte identificados
        self.stdout.write("Buscando registros correspondientes en tblrec_caracteristicas...")
        db_qs = tblrec_caracteristicas.objects.filter(num_parte_id__in=partes_en_csv)
        total_en_db_partes = db_qs.count()
        self.stdout.write(f"Total registros existentes en BD para estos números de parte: {total_en_db_partes}")

        ids_a_actualizar = []
        ejemplos_actualizados = []

        for rec in db_qs.iterator():
            c_val = parse_num(rec.caracteristica)
            m_val = rec.mas
            if c_val is not None and m_val is not None and c_val < m_val:
                key = (rec.num_parte_id.strip().upper(), round(c_val, 6), round(m_val, 6))
                if key in csv_lookup:
                    # Debe actualizarse si 'menos' no es NULL ya
                    if rec.menos is not None:
                        ids_a_actualizar.append(rec.id_caracteristica)
                        if len(ejemplos_actualizados) < 5 or rec.num_parte_id.strip().upper() == 'X278362900002':
                            ejemplos_actualizados.append({
                                'id': rec.id_caracteristica,
                                'num_parte': rec.num_parte_id,
                                'caracteristica': rec.caracteristica,
                                'mas': rec.mas,
                                'menos_actual': rec.menos,
                            })

        self.stdout.write(f"Registros en BD que coinciden y requieren actualizar 'menos' -> NULL: {len(ids_a_actualizar)}")

        if not ids_a_actualizar:
            self.stdout.write(self.style.SUCCESS("No hay registros pendientes de actualización."))
            return

        self.stdout.write("Ejemplos de registros a modificar:")
        for ej in ejemplos_actualizados[:8]:
            self.stdout.write(f"  - ID={ej['id']}, NP={ej['num_parte']}, Característica={ej['caracteristica']}, Más={ej['mas']}, Menos={ej['menos_actual']} -> Menos=NULL")

        if dry_run:
            self.stdout.write(self.style.WARNING(f"\nDRY-RUN COMPLETADO: Se actualizarían {len(ids_a_actualizar)} registros."))
            return

        # Aplicar actualización masiva por lotes
        BATCH_SIZE = 1000
        total_modificados = 0
        with transaction.atomic():
            for i in range(0, len(ids_a_actualizar), BATCH_SIZE):
                batch_ids = ids_a_actualizar[i:i + BATCH_SIZE]
                count = tblrec_caracteristicas.objects.filter(id_caracteristica__in=batch_ids).update(menos=None)
                total_modificados += count
                self.stdout.write(f"  Actualizados {total_modificados}/{len(ids_a_actualizar)} registros...")

        self.stdout.write(self.style.SUCCESS(f"\nÉXITO: Se actualizaron exitosamente {total_modificados} registros en tblrec_caracteristicas."))

        # Verificación directa de X278362900002
        x_rec = tblrec_caracteristicas.objects.filter(num_parte_id='X278362900002', caracteristica='0.506').first()
        if x_rec:
            self.stdout.write(f"\nVerificación de ejemplo X278362900002 (ID={x_rec.id_caracteristica}):")
            self.stdout.write(f"  caracteristica: {x_rec.caracteristica}")
            self.stdout.write(f"  mas:            {x_rec.mas}")
            self.stdout.write(f"  menos:          {x_rec.menos} (Esperado: None)")
            self.stdout.write(f"  limite_min:     {x_rec.limite_min} (Esperado: 0.506)")
            self.stdout.write(f"  limite_max:     {x_rec.limite_max} (Esperado: 0.508)")
