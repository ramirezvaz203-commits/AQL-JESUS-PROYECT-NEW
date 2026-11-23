from django.db import migrations, models


def agregar_columna_planta(apps, schema_editor):
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        columnas = {
            col.name.lower()
            for col in connection.introspection.get_table_description(cursor, 'tblrec_registros')
        }
        if 'planta' not in columnas:
            cursor.execute("ALTER TABLE tblrec_registros ADD COLUMN Planta INT NULL DEFAULT NULL;")


class Migration(migrations.Migration):

    dependencies = [
        ('reportes', '0004_consecutivorechazo'),
        ('listado_inspeccion', '0002_alter_tblrec_registros_lote'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(agregar_columna_planta, migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.AddField(
                    model_name='registroinspeccion',
                    name='planta',
                    field=models.IntegerField(blank=True, db_column='Planta', null=True),
                ),
            ],
        ),
    ]
