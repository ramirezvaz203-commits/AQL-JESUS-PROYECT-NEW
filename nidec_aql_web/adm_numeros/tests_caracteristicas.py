import json
from django.test import TestCase, Client
from django.urls import reverse
from django.db import connection
from adm_numeros.models import tblrec_catalogonp, tblrec_caracteristicas, herramientas


class CaracteristicasCalculoTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tblrec_catalogonp (
                    Num_Parte VARCHAR(50) PRIMARY KEY,
                    Descripcion VARCHAR(50),
                    Num_ECO INT
                );
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tbl_herramientas (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    gage_nid VARCHAR(100) NULL,
                    descripcion VARCHAR(150),
                    estado_cal VARCHAR(50) NULL,
                    ultima_cal DATE NULL,
                    proxima_cal DATE NULL,
                    tipo_cal VARCHAR(50) NULL,
                    condicion VARCHAR(50) NULL,
                    cantidad_disponible INT DEFAULT 1
                );
            """)
            for col_def in (
                "gage_nid VARCHAR(100) NULL",
                "estado_cal VARCHAR(50) NULL",
                "ultima_cal DATE NULL",
                "proxima_cal DATE NULL",
                "tipo_cal VARCHAR(50) NULL",
                "condicion VARCHAR(50) NULL",
                "cantidad_disponible INT DEFAULT 1",
            ):
                try:
                    cursor.execute(f"ALTER TABLE tbl_herramientas ADD COLUMN {col_def};")
                except Exception:
                    pass
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tblrec_caracteristicas (
                    id_caracteristica INT AUTO_INCREMENT PRIMARY KEY,
                    Numero_Parte VARCHAR(50),
                    caracteristica VARCHAR(100),
                    mas DOUBLE,
                    menos DOUBLE,
                    met_inspeccion VARCHAR(100),
                    categoria VARCHAR(50)
                );
            """)

    def setUp(self):
        self.client = Client()
        self.np_test = 'TEST-PART-123'
        self.url = reverse('adm_numeros:api_agregar_caracteristica')

    def test_agregar_caracteristica_nominal(self):
        payload = {
            'num_parte': self.np_test,
            'tipo': 'NOMINAL',
            'nominal': '4.094',
            'tolerancia_mas': 0.005,
            'tolerancia_menos': 0.005,
            'met_inspeccion': 'VERNIER'
        }
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        if response.status_code != 200:
            print("ERROR IN TEST:", response.status_code, response.content)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['caracteristica']['caracteristica'], '4.094')
        self.assertEqual(data['caracteristica']['mas'], 0.005)
        self.assertEqual(data['caracteristica']['menos'], 0.005)
        self.assertEqual(data['caracteristica']['met_inspeccion'], 'VERNIER')
        self.assertEqual(data['caracteristica']['categoria'], 'MEDIBLE')

        caract_db = tblrec_caracteristicas.objects.filter(num_parte_id=self.np_test).first()
        self.assertIsNotNone(caract_db)
        self.assertEqual(caract_db.caracteristica, '4.094')
        self.assertEqual(caract_db.mas, 0.005)
        self.assertEqual(caract_db.menos, 0.005)

    def test_agregar_caracteristica_max_min(self):
        payload = {
            'num_parte': self.np_test,
            'tipo': 'MAX_MIN',
            'min_val': 0.6245,
            'max_val': 0.6249,
            'met_inspeccion': 'AIR RING GAGE'
        }
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        if response.status_code != 200:
            print("ERROR IN TEST:", response.status_code, response.content)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        # Rango directo: inferior en caracteristica, superior en mas, menos vacía
        self.assertEqual(data['caracteristica']['caracteristica'], '0.6245')
        self.assertEqual(data['caracteristica']['mas'], 0.6249)
        self.assertEqual(data['caracteristica']['menos'], '')
        self.assertEqual(data['caracteristica']['met_inspeccion'], 'AIR RING GAGE')
        self.assertEqual(data['caracteristica']['categoria'], 'MEDIBLE')

        caract_db = tblrec_caracteristicas.objects.filter(num_parte_id=self.np_test, met_inspeccion='AIR RING GAGE').first()
        self.assertIsNotNone(caract_db)
        self.assertEqual(caract_db.caracteristica, '0.6245')
        self.assertEqual(caract_db.mas, 0.6249)
        self.assertIsNone(caract_db.menos)
        self.assertEqual(caract_db.limite_min, 0.6245)
        self.assertEqual(caract_db.limite_max, 0.6249)

    def test_agregar_caracteristica_visual(self):
        payload = {
            'num_parte': self.np_test,
            'tipo': 'VISUAL',
            'caracteristica': 'COLOR BLUE DYKEM',
            'met_inspeccion': 'VISUAL'
        }
        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        if response.status_code != 200:
            print("ERROR IN TEST:", response.status_code, response.content)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['caracteristica']['caracteristica'], 'COLOR BLUE DYKEM')
        self.assertEqual(data['caracteristica']['mas'], 0.0)
        self.assertEqual(data['caracteristica']['menos'], 0.0)
        self.assertEqual(data['caracteristica']['categoria'], 'VISUAL')
