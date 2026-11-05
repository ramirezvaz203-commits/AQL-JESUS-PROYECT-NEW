"""
Script para clasificar y actualizar masivamente skip_lot_habilitado en tblrec_partprov
con base en la matriz de componentes y números de parte.
"""
import os
import django
import openpyxl

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nidec_aql_web.settings')
django.setup()

from adm_numeros.models import tblrec_partprov

excel_path = r'C:\Users\NMC129D\Downloads\componentes (1).xlsx'
wb = openpyxl.load_workbook(excel_path, data_only=True)
sheet = wb.active
rows = list(sheet.iter_rows(values_only=True))[1:]

si_parts = set()
no_parts = set()

for r in rows:
    np = str(r[0]).strip() if r[0] is not None else ''
    skip = str(r[2]).strip().upper() if r[2] is not None else ''
    no_skip = str(r[3]).strip().upper() if r[3] is not None else ''
    if not np:
        continue
    if no_skip == 'NO':
        no_parts.add(np)
    elif skip == 'SI':
        si_parts.add(np)

# Resolución de conflicto para R258350030000 (prevalece NO por seguridad de componente térmico)
if 'R258350030000' in no_parts:
    si_parts.discard('R258350030000')

print(f"Total únicos clasificados como SI (Skip Lot): {len(si_parts)}")
print(f"Total únicos clasificados como NO (No Skip Lot): {len(no_parts)}")

# Guardar archivos de texto con solo números de parte
output_dir = os.path.dirname(os.path.abspath(__file__))
path_si = os.path.join(output_dir, 'numeros_parte_skiplot_SI.txt')
path_no = os.path.join(output_dir, 'numeros_parte_skiplot_NO.txt')

with open(path_si, 'w', encoding='utf-8') as f:
    for p in sorted(si_parts):
        f.write(f"{p}\n")

with open(path_no, 'w', encoding='utf-8') as f:
    for p in sorted(no_parts):
        f.write(f"{p}\n")

print(f"Guardados listados de números de parte en:")
print(f" - {path_si}")
print(f" - {path_no}")

# Mapeo con la base de datos
db_parts = set(tblrec_partprov.objects.values_list('num_parte_id', flat=True))
db_map = {p.upper().strip(): p for p in db_parts if p}

si_db_keys = set()
for p in si_parts:
    if p in db_parts:
        si_db_keys.add(p)
    elif p.upper() in db_map:
        si_db_keys.add(db_map[p.upper()])

no_db_keys = set()
for p in no_parts:
    if p in db_parts:
        no_db_keys.add(p)
    elif p.upper() in db_map:
        no_db_keys.add(db_map[p.upper()])

# Actualización en base de datos
updated_si = tblrec_partprov.objects.filter(num_parte_id__in=si_db_keys).update(
    skip_lot_habilitado=True,
    skiplot_habilitado=True
)

updated_no = tblrec_partprov.objects.filter(num_parte_id__in=no_db_keys).update(
    skip_lot_habilitado=False,
    skiplot_habilitado=False,
    estado_skiplot='CALIFICANDO'
)

print(f"\n--- RESULTADO DE ACTUALIZACIÓN EN BD (tblrec_partprov) ---")
print(f"Registros HABILITADOS (skip_lot_habilitado = True): {updated_si} (de {len(si_db_keys)} números de parte en BD)")
print(f"Registros DESHABILITADOS (skip_lot_habilitado = False): {updated_no} (de {len(no_db_keys)} números de parte en BD)")

# Estado global actual
total = tblrec_partprov.objects.count()
hab_true = tblrec_partprov.objects.filter(skip_lot_habilitado=True).count()
hab_false = tblrec_partprov.objects.filter(skip_lot_habilitado=False).count()
print(f"\nEstado global actual de tblrec_partprov ({total} registros):")
print(f" - Habilitados: {hab_true}")
print(f" - Deshabilitados: {hab_false}")

