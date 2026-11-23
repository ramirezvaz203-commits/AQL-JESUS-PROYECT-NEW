"""
=============================================================================
PRUEBAS UNITARIAS: LÓGICA DE CONTROL SKIP-LOT (9 SALTEOS CONSECUTIVOS)
=============================================================================
Verifica:
1. REGLA CERO: Bloqueo cuando skip_lot_habilitado=False (Inspección C=0 obligatoria).
2. SKIP-LOT HABILITADO: 9 lotes consecutivos evaluados como SALTAR.
3. 10° LOTE (Auditoría periódica): Debe evaluarse como INSPECCIONAR.
4. Reinicio de ciclo: Si la auditoría física es aprobada, el contador se reinicia a 0.
5. Persistencia de inspección: Si la auditoría física es rechazada, se mantiene requiriendo inspección.
6. Aprobación automática: procesar_salteo_automatico crea registro SKIPLOT e incrementa racha.
7. Integración con formulario: Casilla en General y ECO guarda skip_lot_habilitado.
=============================================================================
"""

import json
from decimal import Decimal
from django.test import TestCase, RequestFactory

from adm_numeros.models import tblrec_catalogonp, tblrec_partprov
from adm_numeros.services_skiplot import (
    evaluar_lote_skiplot,
    procesar_resultado_inspeccion,
    procesar_salteo_automatico,
    ESTADO_CALIFICANDO,
    ESTADO_SKIP_LOT,
    ESTADO_INTERRUMPIDO,
    DECISION_INSPECCIONAR,
    DECISION_SALTAR,
    MAX_SALTEOS_CONSECUTIVOS,
)
from adm_numeros.views import api_guardar_np
from listado_inspeccion.utils import obtener_muestra_aql


class ControlSkipLotNueveSalteosTests(TestCase):
    """Batería de pruebas unitarias para la lógica simplificada de 9 salteos Skip-Lot."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tblrec_materialinspeccion (
                    Id_T INT AUTO_INCREMENT PRIMARY KEY,
                    Item VARCHAR(100),
                    Prioridad INT,
                    DateT DATETIME,
                    Quantity INT,
                    Supplier VARCHAR(100),
                    UOM VARCHAR(50),
                    STransaction VARCHAR(20),
                    Tipo INT,
                    Fecha DATETIME
                );
            """)
            cursor.execute("DROP TABLE IF EXISTS tblrec_registros;")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tblrec_registros (
                    id_registro INT AUTO_INCREMENT PRIMARY KEY,
                    Num_Parte VARCHAR(255),
                    Fecha_Registro DATE,
                    Fecha_Fin TIME,
                    Num_OR INT,
                    Num_Desviacion INT,
                    Num_sir INT,
                    descripcion VARCHAR(50),
                    inspector VARCHAR(100),
                    lote VARCHAR(100),
                    proveedor VARCHAR(150),
                    Componente VARCHAR(255),
                    estado VARCHAR(50),
                    Cantidad_Lote VARCHAR(53),
                    Tipo_Lote VARCHAR(50),
                    Muestra_Medible INT,
                    Muestra_Visual INT,
                    Aql_Medible VARCHAR(53),
                    Aql_visual VARCHAR(53),
                    PPMS_Medibles VARCHAR(50),
                    PPMS_Totales VARCHAR(50),
                    fecha_manufactura DATETIME,
                    Planta INT NULL DEFAULT NULL,
                    Sub_Id INT NULL DEFAULT NULL
                );
            """)

    @classmethod
    def tearDownClass(cls):
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS tblrec_materialinspeccion;")
            cursor.execute("DROP TABLE IF EXISTS tblrec_registros;")
        super().tearDownClass()

    def setUp(self):
        """Inicializa entorno de pruebas con un número de parte y proveedor de prueba."""
        self.factory = RequestFactory()
        self.np_test = tblrec_catalogonp.objects.create(
            num_parte="TEST-SKIPLOT-01",
            descripcion="COMPONENTE PRUEBA SKIPLOT",
            num_eco=1001
        )
        self.partprov = tblrec_partprov.objects.create(
            num_parte=self.np_test,
            proveedor="PROVEEDOR INDUSTRIAL TEST",
            aql_orig_visual=1.0,
            aql_actual_visual=1.0,
            aql_orig_medible=1.0,
            aql_actual_medible=1.0,
            skip_lot_habilitado=True,
            skiplot_habilitado=True,
            estado_skiplot=ESTADO_SKIP_LOT,
            lotes_consecutivos_aprobados=0,
            lotes_saltar=9,
        )

    def test_01_tabla_c_cero_integracion(self):
        """Verifica que la matriz de aceptación cero C=0 retorne las muestras correctas."""
        self.assertEqual(obtener_muestra_aql(50, 1.0), 13)
        self.assertEqual(obtener_muestra_aql(500, 1.0), 29)
        self.assertEqual(obtener_muestra_aql(100, 0.65), 20)
        self.assertEqual(obtener_muestra_aql(1, 1.0), 0)

    def test_02_regla_cero_deshabilitado_fuerza_inspeccion(self):
        """Si skip_lot_habilitado es False, forzar inspección lote a lote obligatoria."""
        self.partprov.skip_lot_habilitado = False
        self.partprov.lotes_consecutivos_aprobados = 5
        self.partprov.save()

        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=500)
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertEqual(decision['estado_skiplot'], ESTADO_CALIFICANDO)
        self.assertEqual(decision['tamano_muestra'], 29)
        self.assertFalse(decision['auditoria_sorpresa'])

    def test_03_skiplot_habilitado_nueve_salteos_consecutivos(self):
        """Cuando skip_lot_habilitado es True, evalúa 9 salteos seguidos."""
        self.partprov.skip_lot_habilitado = True
        for i in range(MAX_SALTEOS_CONSECUTIVOS):
            self.partprov.lotes_consecutivos_aprobados = i
            decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=200)
            self.assertEqual(decision['decision'], DECISION_SALTAR, f"El salteo {i+1} debió ser SALTAR")
            self.assertEqual(decision['tamano_muestra'], 0)
            self.assertEqual(decision['estado_skiplot'], ESTADO_SKIP_LOT)

    def test_04_decimo_lote_auditoria_obligatoria(self):
        """Al alcanzar 9 salteos consecutivos, el 10° lote debe ser inspeccionado."""
        self.partprov.skip_lot_habilitado = True
        self.partprov.lotes_consecutivos_aprobados = 9
        self.partprov.save()

        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=200)
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertEqual(decision['tamano_muestra'], 20)  # n para N=200, AQL=1.0
        self.assertTrue(decision['auditoria_sorpresa'])

    def test_05_auditoria_aprobada_reinicia_ciclo(self):
        """Al aprobar la auditoría de control (lote 10), el contador se reinicia a 0."""
        self.partprov.lotes_consecutivos_aprobados = 9
        self.partprov.save()

        res = procesar_resultado_inspeccion(self.partprov, aprobado=True, piezas_auditadas=27)
        self.assertEqual(res['lotes_consecutivos_aprobados'], 0)
        self.assertEqual(res['estado_nuevo'], ESTADO_SKIP_LOT)

        # La siguiente evaluación debe volver a ser SALTAR
        self.partprov.refresh_from_db()
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=200)
        self.assertEqual(decision['decision'], DECISION_SALTAR)

    def test_06_auditoria_rechazada_mantiene_inspeccion(self):
        """Si la auditoría es rechazada, se mantiene requiriendo inspección."""
        self.partprov.lotes_consecutivos_aprobados = 9
        self.partprov.save()

        res = procesar_resultado_inspeccion(self.partprov, aprobado=False, piezas_auditadas=27)
        self.assertEqual(res['lotes_consecutivos_aprobados'], MAX_SALTEOS_CONSECUTIVOS)
        self.assertEqual(res['estado_nuevo'], ESTADO_INTERRUMPIDO)

        # El siguiente lote sigue requiriendo inspección
        self.partprov.refresh_from_db()
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=200)
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)

    def test_07_procesar_salteo_automatico_crea_registro_y_suma_racha(self):
        """Verifica que procesar_salteo_automatico cree el registro SKIPLOT e incremente la racha."""
        from listado_inspeccion.models import MaterialInspec
        from reportes.models import RegistroInspeccion

        mat = MaterialInspec.objects.create(
            Item=self.np_test.num_parte,
            Supplier=self.partprov.proveedor,
            qty=150,
            UOm="PZA"
        )

        racha_inicial = self.partprov.lotes_consecutivos_aprobados or 0
        registro = procesar_salteo_automatico(
            partprov=self.partprov,
            material_inspec=mat,
            lote_str="LOTE-PRUEBA-99",
            inspector_nombre="Test Auditor"
        )

        self.assertIsNotNone(registro)
        self.assertEqual(registro.descripcion, "SKIPLOT")
        self.assertEqual(registro.estado, "ACEPTADO")
        self.assertEqual(registro.muestra_medible, 0)
        self.assertEqual(registro.muestra_visual, 0)

        self.partprov.refresh_from_db()
        self.assertEqual(self.partprov.lotes_consecutivos_aprobados, racha_inicial + 1)

    def test_08_api_guardar_checkbox_superior(self):
        """Verifica que api_guardar_np guarde la casilla superior de skip_lot_habilitado."""
        url = '/adm_numeros/api/guardar-np/'
        payload = {
            'num_parte': self.np_test.num_parte,
            'proveedor': self.partprov.proveedor,
            'descripcion': 'DESCRIPCION ACTUALIZADA',
            'eco': 2002,
            'aql_medible': 0.65,
            'aql_visual': 0.65,
            'skip_lot_habilitado': True,
            'alerta_calidad': True,
            'caracteristicas': []
        }

        req = self.factory.post(url, data=json.dumps(payload), content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 200)

        self.partprov.refresh_from_db()
        self.assertTrue(self.partprov.skip_lot_habilitado)
        self.assertTrue(self.partprov.alerta_calidad)
        self.assertEqual(self.partprov.lotes_saltar, 9)

        self.np_test.refresh_from_db()
        self.assertTrue(self.np_test.alerta_calidad)

        # Ahora deshabilitar
        payload['skip_lot_habilitado'] = False
        payload['alerta_calidad'] = False
        req2 = self.factory.post(url, data=json.dumps(payload), content_type='application/json')
        res2 = api_guardar_np(req2)
        self.assertEqual(res2.status_code, 200)

        self.partprov.refresh_from_db()
        self.assertFalse(self.partprov.skip_lot_habilitado)
        self.assertFalse(self.partprov.alerta_calidad)

        self.np_test.refresh_from_db()
        self.assertFalse(self.np_test.alerta_calidad)

    def test_09_inspeccion_iniciada_omite_skiplot(self):
        """
        Si la inspección ya fue iniciada (al menos una característica evaluada),
        evaluar_lote_skiplot debe forzar INSPECCIONAR y omitir el salteo Skip-Lot.
        """
        self.partprov.skip_lot_habilitado = True
        self.partprov.lotes_consecutivos_aprobados = 2
        self.partprov.save()

        decision = evaluar_lote_skiplot(
            self.partprov,
            cantidad_lote=200,
            rand_val=0.05,
            inspeccion_iniciada=True
        )
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertFalse(decision['auditoria_sorpresa'])
        self.assertTrue(decision['inspeccion_iniciada'])
        self.assertEqual(decision['tamano_muestra'], 20)
