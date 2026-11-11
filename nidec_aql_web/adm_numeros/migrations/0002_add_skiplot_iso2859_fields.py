"""
Migración aditiva para soporte dinámico de Skip-Lot (ISO 2859-3).
Respeta estrictamente la REGLA DE ORO: No elimina ni altera columnas previas.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('adm_numeros', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE TABLE IF NOT EXISTS tblrec_catalogonp (
                    Num_Parte VARCHAR(50) PRIMARY KEY,
                    Descripcion VARCHAR(50),
                    Num_ECO INT,
                    alerta_calidad TINYINT(1) DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS tblrec_partprov (
                    id_partprov INT AUTO_INCREMENT PRIMARY KEY,
                    Num_parte VARCHAR(50) NOT NULL,
                    proveedor VARCHAR(150) NOT NULL,
                    Aql_orig_Medible FLOAT,
                    Aql_orig_Visual FLOAT,
                    Aql_Actual_Medible FLOAT,
                    Aql_Actual_Visual FLOAT,
                    skiplot_habilitado TINYINT(1) DEFAULT 0,
                    meta_lotes INT DEFAULT 5,
                    lotes_saltar INT DEFAULT 3,
                    frecuencia_auditoria DECIMAL(5,2) DEFAULT 0.20,
                    skip_lot_habilitado TINYINT(1) DEFAULT 0,
                    frecuencia_auditoria_limite DECIMAL(5,4) DEFAULT 0.2000,
                    meta_lotes_aprobados INT DEFAULT 10,
                    meta_piezas_acumuladas INT DEFAULT 100,
                    estado_skiplot VARCHAR(20) DEFAULT 'CALIFICANDO',
                    lotes_consecutivos_aprobados INT DEFAULT 0,
                    muestras_acumuladas_visual INT DEFAULT 0,
                    alerta_calidad TINYINT(1) DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS tblrec_caracteristicas (
                    id_caracteristica INT AUTO_INCREMENT PRIMARY KEY,
                    Numero_Parte VARCHAR(50) NOT NULL,
                    caracteristica VARCHAR(100),
                    mas FLOAT,
                    menos FLOAT,
                    met_inspeccion VARCHAR(100),
                    categoria VARCHAR(50)
                );

                CREATE TABLE IF NOT EXISTS tbl_herramientas (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    descripcion VARCHAR(100)
                );

                ALTER TABLE tblrec_partprov 
                ADD COLUMN IF NOT EXISTS skip_lot_habilitado TINYINT(1) DEFAULT 0,
                ADD COLUMN IF NOT EXISTS frecuencia_auditoria_limite DECIMAL(5,4) DEFAULT 0.2000,
                ADD COLUMN IF NOT EXISTS meta_lotes_aprobados INT(11) DEFAULT 10,
                ADD COLUMN IF NOT EXISTS meta_piezas_acumuladas INT(11) DEFAULT 100,
                ADD COLUMN IF NOT EXISTS estado_skiplot VARCHAR(20) DEFAULT 'CALIFICANDO',
                ADD COLUMN IF NOT EXISTS lotes_consecutivos_aprobados INT(11) DEFAULT 0,
                ADD COLUMN IF NOT EXISTS muestras_acumuladas_visual INT(11) DEFAULT 0;
            """,
            reverse_sql="""
                -- Preservación de estructura según Regla de Oro
            """
        ),
    ]
