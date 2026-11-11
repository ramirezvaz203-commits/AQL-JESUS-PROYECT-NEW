"""
Migración aditiva para campo alerta_calidad en Catálogo de Números de Parte y Partes-Proveedores.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('adm_numeros', '0002_add_skiplot_iso2859_fields'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE tblrec_catalogonp 
                ADD COLUMN IF NOT EXISTS alerta_calidad TINYINT(1) DEFAULT 0;

                ALTER TABLE tblrec_partprov 
                ADD COLUMN IF NOT EXISTS alerta_calidad TINYINT(1) DEFAULT 0;
            """,
            reverse_sql="""
                -- Preservación
            """
        ),
    ]
