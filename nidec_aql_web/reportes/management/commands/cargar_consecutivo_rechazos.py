import csv
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from reportes.models import ConsecutivoRechazo


DEFAULT_CSV_PATH = Path(__file__).resolve().parents[2] / 'data' / 'consecutivo_rechazos.csv'


class Command(BaseCommand):
    """Carga el historial de rechazos consecutivos en tblrec_consecutivo_rechazos."""

    help = 'Importa los registros históricos de rechazos consecutivos desde CSV sin sobrescribir folios existentes.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--csv',
            default=str(DEFAULT_CSV_PATH),
            help='Ruta al archivo CSV de rechazos consecutivos.',
        )

    def handle(self, *args, **options):
        csv_path = Path(options['csv'])
        if not csv_path.exists():
            self.stderr.write(self.style.ERROR(f'No se encontró el archivo CSV: {csv_path}'))
            return

        registros = []
        with csv_path.open('r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                folio_raw = (row.get('Consecutivo') or '').strip()
                if not folio_raw:
                    continue
                registros.append(ConsecutivoRechazo(
                    consecutivo=int(folio_raw),
                    numero_parte=(row.get('Numero de Parte ') or row.get('Numero de Parte') or '').strip()[:255],
                    descripcion=(row.get('Descripcion') or '').strip()[:255],
                    cantidad=(row.get('Cantidad') or '').strip()[:100],
                    lote=(row.get('Lote') or '').strip()[:100],
                    proveedor=(row.get('Proveedor') or '').strip()[:255],
                    fecha_rechazo=(row.get('fecha d Rechazo') or '').strip()[:100],
                    defecto=(row.get('Defecto') or '').strip(),
                    responsable=(row.get('Responsable') or '').strip()[:150],
                ))

        with transaction.atomic():
            ConsecutivoRechazo.objects.bulk_create(
                registros,
                batch_size=500,
                ignore_conflicts=True,
            )

        total_db = ConsecutivoRechazo.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f'Procesadas {len(registros)} filas del CSV. Total actual en tblrec_consecutivo_rechazos: {total_db}.'
        ))
