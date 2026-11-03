from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('listado_inspeccion', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE TABLE IF NOT EXISTS tblrec_registros (
                    id_registro INT AUTO_INCREMENT PRIMARY KEY,
                    lote VARCHAR(100) NULL DEFAULT '',
                    fecha_manufactura DATETIME NULL,
                    Num_Parte VARCHAR(255) NULL,
                    proveedor VARCHAR(50) NULL,
                    componente VARCHAR(255) NULL,
                    Aql_Medible VARCHAR(53) NULL,
                    Aql_visual VARCHAR(53) NULL,
                    Cantidad_Lote VARCHAR(53) NULL,
                    Tipo_Lote VARCHAR(50) NULL,
                    Muestra_Medible INT(11) NULL,
                    Muestra_Visual INT(11) NULL,
                    PPMS_Medibles VARCHAR(50) NULL,
                    PPMS_Totales VARCHAR(50) NULL,
                    Fecha_Registro VARCHAR(50) NULL,
                    Fecha_Fin VARCHAR(50) NULL,
                    Num_OR INT(11) NULL,
                    Num_Desviacion INT(11) NULL,
                    Num_sir INT(11) NULL,
                    estado VARCHAR(50) NULL,
                    descripcion VARCHAR(500) NULL,
                    inspector VARCHAR(50) NULL
                );
                ALTER TABLE tblrec_registros MODIFY lote VARCHAR(100) NULL DEFAULT '';
            """,
            reverse_sql="ALTER TABLE tblrec_registros MODIFY lote INT(11) NULL DEFAULT NULL;",
        ),
    ]
