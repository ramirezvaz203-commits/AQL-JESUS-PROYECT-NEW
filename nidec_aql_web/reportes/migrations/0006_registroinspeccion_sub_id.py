import random
from django.db import migrations, models


def generar_sub_id_migracion():
    return random.randint(100000, 999999)


def agregar_y_poblar_sub_id(apps, schema_editor):
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        columnas = {
            col.name.lower()
            for col in connection.introspection.get_table_description(cursor, 'tblrec_registros')
        }
        if 'sub_id' not in columnas:
            cursor.execute("ALTER TABLE tblrec_registros ADD COLUMN Sub_Id INT NULL DEFAULT NULL;")

        cursor.execute("SELECT id_registro FROM tblrec_registros WHERE Sub_Id IS NULL OR Sub_Id = 0;")
        ids_sin_sub = [row[0] for row in cursor.fetchall()]
        for id_reg in ids_sin_sub:
            cursor.execute(
                "UPDATE tblrec_registros SET Sub_Id = %s WHERE id_registro = %s;",
                [random.randint(100000, 999999), id_reg],
            )


class Migration(migrations.Migration):

    dependencies = [
        ('reportes', '0005_registroinspeccion_planta'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(agregar_y_poblar_sub_id, migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.AddField(
                    model_name='registroinspeccion',
                    name='sub_id',
                    field=models.IntegerField(blank=True, db_column='Sub_Id', default=generar_sub_id_migracion, null=True),
                ),
            ],
        ),
    ]
