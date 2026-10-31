"""
=============================================================================
PRUEBAS UNITARIAS: MOTOR DINÁMICO DE DECISIONES SKIP-LOT (ISO 2859-3)
=============================================================================
Verifica rigurosamente:
1. REGLA CERO (Filtro Maestro): Bloqueo cuando skip_lot_habilitado=False.
2. Fase 'CALIFICANDO': Contadores, búsqueda C=0 y trigger automático por metas (10 a 30 lotes, 50 a 200 piezas).
3. Fase 'SKIP_LOT': Salteo probabilístico (dado > f) y auditoría sorpresa (dado <= f).
4. Penalización a 'INTERRUMPIDO' ante fallo en auditoría sorpresa.
5. Fase 'INTERRUMPIDO': Bloqueo de salteos y salida autónoma tras 4 aprobados.
6. Integración con matriz de muestreo AQL C=0.
7. Validación de rangos permitidos para el supervisor (10-30 lotes y 50-200 piezas).
=============================================================================
"""

import json
from decimal import Decimal
from django.test import TestCase, RequestFactory

from adm_numeros.models import tblrec_catalogonp, tblrec_partprov
from adm_numeros.services_skiplot import (
    evaluar_lote_skiplot,
    procesar_resultado_inspeccion,
    ESTADO_CALIFICANDO,
    ESTADO_SKIP_LOT,
    ESTADO_INTERRUMPIDO,
    DECISION_INSPECCIONAR,
    DECISION_SALTAR,
    META_RECUPERACION_INTERRUMPIDO,
)
from adm_numeros.views import api_guardar_np
from listado_inspeccion.utils import obtener_muestra_aql


class MotorSkipLotISO2859Tests(TestCase):
    """Batería de pruebas unitarias para el motor dinámico de Skip-Lot."""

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
                    fecha_manufactura DATETIME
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
        # Crear número de parte de prueba
        self.np_test, _ = tblrec_catalogonp.objects.get_or_create(
            num_parte="TEST-SKIPLOT-01",
            defaults={"descripcion": "Componente de Prueba Skip-Lot", "num_eco": 1234}
        )

        # Crear relación parte-proveedor con configuración dinámica en rangos normativos
        self.partprov = tblrec_partprov.objects.create(
            num_parte=self.np_test,
            proveedor="PROVEEDOR INDUSTRIAL TEST",
            aql_orig_visual=1.0,
            aql_actual_visual=1.0,
            aql_orig_medible=1.0,
            aql_actual_medible=1.0,
            # Configuración dinámica ISO 2859-3 (Supervisor: 10-30 lotes, 50-200 piezas)
            skip_lot_habilitado=True,
            frecuencia_auditoria_limite=Decimal('0.2000'),
            meta_lotes_aprobados=10,
            meta_piezas_acumuladas=130,
            estado_skiplot=ESTADO_CALIFICANDO,
            lotes_consecutivos_aprobados=0,
            muestras_acumuladas_visual=0,
            # Legacy
            skiplot_habilitado=True,
            meta_lotes=10,
            lotes_saltar=3,
        )

    def test_01_tabla_c_cero_integracion(self):
        """Verifica que la matriz de aceptación cero C=0 retorne las muestras normativas."""
        # AQL 1.0, lote N=50 -> n=13
        self.assertEqual(obtener_muestra_aql(50, 1.0), 13)
        # AQL 1.0, lote N=500 -> n=29
        self.assertEqual(obtener_muestra_aql(500, 1.0), 29)
        # AQL 0.65, lote N=100 -> n=20
        self.assertEqual(obtener_muestra_aql(100, 0.65), 20)
        # Lote muy pequeño (< 2)
        self.assertEqual(obtener_muestra_aql(1, 1.0), 0)

    def test_02_regla_cero_filtro_maestro(self):
        """
        REGLA CERO: Si skip_lot_habilitado es False, forzar inspección lote a lote,
        ignorar rachas/cálculos probabilísticos y mantener el estado en CALIFICANDO.
        """
        self.partprov.skip_lot_habilitado = False
        self.partprov.estado_skiplot = ESTADO_SKIP_LOT  # Intentar estado activo
        self.partprov.lotes_consecutivos_aprobados = 20
        self.partprov.save()

        # Evaluación con dado que normalmente provocaría salteo (0.90 > 0.20)
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=500, rand_val=0.90)

        # Debe forzar INSPECCIONAR y forzar estado a CALIFICANDO
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertEqual(decision['estado_skiplot'], ESTADO_CALIFICANDO)
        self.assertEqual(decision['tamano_muestra'], 29)  # Muestra C=0 para N=500, AQL=1.0
        self.assertFalse(decision['auditoria_sorpresa'])

    def test_03_fase_calificando_acumulacion_y_trigger_automatico(self):
        """
        FASE CALIFICANDO:
        1. Evalúa lote -> Debe exigir inspección.
        2. Al aprobar, acumula lotes (+1) y piezas auditadas (+n).
        3. Trigger: al llegar a meta_lotes (10) y meta_piezas (130), pasa automáticamente a SKIP_LOT.
        """
        self.partprov.estado_skiplot = ESTADO_CALIFICANDO
        self.partprov.meta_lotes_aprobados = 10
        self.partprov.meta_piezas_acumuladas = 130  # 10 lotes de n=13
        self.partprov.lotes_consecutivos_aprobados = 9
        self.partprov.muestras_acumuladas_visual = 117
        self.partprov.save()

        # Lote evaluado en CALIFICANDO
        eval_1 = evaluar_lote_skiplot(self.partprov, cantidad_lote=50)
        self.assertEqual(eval_1['decision'], DECISION_INSPECCIONAR)
        self.assertEqual(eval_1['tamano_muestra'], 13)

        # Lote 10 aprobado (+13 piezas) -> Cumple metas (10 lotes y 130 piezas)
        res_10 = procesar_resultado_inspeccion(self.partprov, aprobado=True, piezas_auditadas=13)
        self.assertEqual(res_10['estado_nuevo'], ESTADO_SKIP_LOT)
        self.assertTrue(res_10['transicion_ocurrida'])
        self.assertEqual(res_10['lotes_consecutivos_aprobados'], 10)
        self.assertEqual(res_10['muestras_acumuladas_visual'], 130)

    def test_04_fase_calificando_reseteo_por_falla(self):
        """Si en CALIFICANDO un lote falla la inspección física, resetea contadores a 0."""
        self.partprov.estado_skiplot = ESTADO_CALIFICANDO
        self.partprov.lotes_consecutivos_aprobados = 8
        self.partprov.muestras_acumuladas_visual = 104
        self.partprov.save()

        res = procesar_resultado_inspeccion(self.partprov, aprobado=False, piezas_auditadas=0)
        self.assertEqual(res['estado_nuevo'], ESTADO_CALIFICANDO)
        self.assertEqual(res['lotes_consecutivos_aprobados'], 0)
        self.assertEqual(res['muestras_acumuladas_visual'], 0)

    def test_05_fase_skiplot_salteo_probabilistico(self):
        """
        FASE SKIP_LOT:
        Si dado > frecuencia_auditoria_limite (ej. 0.85 > 0.20) -> SALTAR LOTE (dictamen directo).
        """
        self.partprov.estado_skiplot = ESTADO_SKIP_LOT
        self.partprov.frecuencia_auditoria_limite = Decimal('0.2000')
        self.partprov.save()

        # Inyectar dado = 0.85 (> 0.20)
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=200, rand_val=0.85)
        self.assertEqual(decision['decision'], DECISION_SALTAR)
        self.assertEqual(decision['tamano_muestra'], 0)
        self.assertFalse(decision['auditoria_sorpresa'])
        self.assertEqual(decision['estado_skiplot'], ESTADO_SKIP_LOT)

    def test_06_fase_skiplot_auditoria_sorpresa_aprobada(self):
        """
        FASE SKIP_LOT:
        Si dado <= frecuencia_auditoria_limite (ej. 0.15 <= 0.20) -> AUDITORÍA SORPRESA.
        Si la auditoría pasa, mantiene estado SKIP_LOT.
        """
        self.partprov.estado_skiplot = ESTADO_SKIP_LOT
        self.partprov.frecuencia_auditoria_limite = Decimal('0.2000')
        self.partprov.save()

        # Inyectar dado = 0.15 (<= 0.20)
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=500, rand_val=0.15)
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertTrue(decision['auditoria_sorpresa'])
        self.assertEqual(decision['tamano_muestra'], 29)  # n para N=500, AQL=1.0
        self.assertEqual(decision['estado_skiplot'], ESTADO_SKIP_LOT)

        # Auditor aprueba la auditoría sorpresa
        res = procesar_resultado_inspeccion(self.partprov, aprobado=True, piezas_auditadas=29)
        self.assertEqual(res['estado_nuevo'], ESTADO_SKIP_LOT)
        self.assertFalse(res['transicion_ocurrida'])

    def test_07_fase_skiplot_falla_auditoria_sorpresa_penalizacion_inmediata(self):
        """
        FASE SKIP_LOT:
        Si falla en auditoría sorpresa -> Transición INMEDIATA a INTERRUMPIDO y reset de contadores a 0.
        """
        self.partprov.estado_skiplot = ESTADO_SKIP_LOT
        self.partprov.lotes_consecutivos_aprobados = 10
        self.partprov.muestras_acumuladas_visual = 150
        self.partprov.save()

        # Auditor RECHAZA el lote en auditoría sorpresa
        res = procesar_resultado_inspeccion(self.partprov, aprobado=False, piezas_auditadas=0)
        self.assertEqual(res['estado_nuevo'], ESTADO_INTERRUMPIDO)
        self.assertTrue(res['transicion_ocurrida'])
        self.assertEqual(res['lotes_consecutivos_aprobados'], 0)
        self.assertEqual(res['muestras_acumuladas_visual'], 0)

    def test_08_fase_interrumpido_bloqueo_y_salida_autonoma(self):
        """
        FASE INTERRUMPIDO:
        1. Salteos bloqueados: debe forzar inspección 100% de los lotes bajo C=0.
        2. Racha de recuperación: al alcanzar 4 lotes consecutivos aprobados, regresa a SKIP_LOT.
        """
        self.partprov.estado_skiplot = ESTADO_INTERRUMPIDO
        self.partprov.lotes_consecutivos_aprobados = 0
        self.partprov.save()

        # Incluso con dado alto (0.99), el salteo está bloqueado
        decision = evaluar_lote_skiplot(self.partprov, cantidad_lote=100, rand_val=0.99)
        self.assertEqual(decision['decision'], DECISION_INSPECCIONAR)
        self.assertEqual(decision['estado_skiplot'], ESTADO_INTERRUMPIDO)
        self.assertEqual(decision['tamano_muestra'], 13)

        # 4 lotes consecutivos aprobados -> TRIGGER DE SALIDA AUTÓNOMA A SKIP_LOT
        for i in range(1, 4):
            r = procesar_resultado_inspeccion(self.partprov, aprobado=True, piezas_auditadas=13)
            self.assertEqual(r['estado_nuevo'], ESTADO_INTERRUMPIDO)
            self.assertEqual(r['lotes_consecutivos_aprobados'], i)

        # Lote 4 aprobado -> Transiciona a SKIP_LOT
        r4 = procesar_resultado_inspeccion(self.partprov, aprobado=True, piezas_auditadas=13)
        self.assertEqual(r4['estado_nuevo'], ESTADO_SKIP_LOT)
        self.assertTrue(r4['transicion_ocurrida'])
        self.assertEqual(r4['lotes_consecutivos_aprobados'], 4)

    def test_09_fase_interrumpido_falla_reinicia_racha(self):
        """Si en INTERRUMPIDO un lote falla antes de llegar a 4, la racha de recuperación se reinicia a 0."""
        self.partprov.estado_skiplot = ESTADO_INTERRUMPIDO
        self.partprov.lotes_consecutivos_aprobados = 3
        self.partprov.save()

        res = procesar_resultado_inspeccion(self.partprov, aprobado=False, piezas_auditadas=0)
        self.assertEqual(res['estado_nuevo'], ESTADO_INTERRUMPIDO)
        self.assertEqual(res['lotes_consecutivos_aprobados'], 0)

    def test_10_api_guardar_validacion_umbrales_supervisor(self):
        """
        Verifica que el endpoint api_guardar_np valide estrictamente los rangos de supervisor:
        - Meta de lotes aprobados: entre 10 y 30.
        - Meta de piezas aprobadas: entre 50 y 200.
        """
        rf = RequestFactory()

        # Caso A: Rechazar lotes < 10
        payload_invalido_lotes_bajo = {
            'num_parte': 'TEST-SKIPLOT-01',
            'proveedor': 'PROVEEDOR INDUSTRIAL TEST',
            'skip_lot_habilitado': True,
            'meta_lotes_aprobados': 9,
            'meta_piezas_acumuladas': 100,
            'frecuencia_auditoria': 0.20
        }
        req = rf.post('/administrar-numeros-parte/api/guardar-np/',
                      data=json.dumps(payload_invalido_lotes_bajo),
                      content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.content)
        self.assertIn('entre 10 y 30 lotes', data['error'])

        # Caso B: Rechazar lotes > 30
        payload_invalido_lotes_alto = {
            'num_parte': 'TEST-SKIPLOT-01',
            'proveedor': 'PROVEEDOR INDUSTRIAL TEST',
            'skip_lot_habilitado': True,
            'meta_lotes_aprobados': 35,
            'meta_piezas_acumuladas': 100,
            'frecuencia_auditoria': 0.20
        }
        req = rf.post('/administrar-numeros-parte/api/guardar-np/',
                      data=json.dumps(payload_invalido_lotes_alto),
                      content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.content)
        self.assertIn('entre 10 y 30 lotes', data['error'])

        # Caso C: Rechazar piezas < 50
        payload_invalido_piezas_bajo = {
            'num_parte': 'TEST-SKIPLOT-01',
            'proveedor': 'PROVEEDOR INDUSTRIAL TEST',
            'skip_lot_habilitado': True,
            'meta_lotes_aprobados': 15,
            'meta_piezas_acumuladas': 40,
            'frecuencia_auditoria': 0.20
        }
        req = rf.post('/administrar-numeros-parte/api/guardar-np/',
                      data=json.dumps(payload_invalido_piezas_bajo),
                      content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.content)
        self.assertIn('entre 50 y 200 piezas', data['error'])

        # Caso D: Rechazar piezas > 200
        payload_invalido_piezas_alto = {
            'num_parte': 'TEST-SKIPLOT-01',
            'proveedor': 'PROVEEDOR INDUSTRIAL TEST',
            'skip_lot_habilitado': True,
            'meta_lotes_aprobados': 15,
            'meta_piezas_acumuladas': 250,
            'frecuencia_auditoria': 0.20
        }
        req = rf.post('/administrar-numeros-parte/api/guardar-np/',
                      data=json.dumps(payload_invalido_piezas_alto),
                      content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.content)
        self.assertIn('entre 50 y 200 piezas', data['error'])

        # Caso E: Aceptar valores dentro del rango (ej. 20 lotes, 150 piezas)
        payload_valido = {
            'num_parte': 'TEST-SKIPLOT-01',
            'proveedor': 'PROVEEDOR INDUSTRIAL TEST',
            'skip_lot_habilitado': True,
            'meta_lotes_aprobados': 20,
            'meta_piezas_acumuladas': 150,
            'frecuencia_auditoria': 0.20,
            'estado_skiplot': 'CALIFICANDO'
        }
        req = rf.post('/administrar-numeros-parte/api/guardar-np/',
                      data=json.dumps(payload_valido),
                      content_type='application/json')
        res = api_guardar_np(req)
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.content)
        self.assertTrue(data['success'])

        # Verificar actualización en BD
        self.partprov.refresh_from_db()
        self.assertEqual(self.partprov.meta_lotes_aprobados, 20)
        self.assertEqual(self.partprov.meta_piezas_acumuladas, 150)

    def test_11_endpoints_ajax_alerta_skiplot(self):
        """
        Prueba los nuevos endpoints AJAX consumidos por la alerta interactiva
        de la estación de inspección (evaluación y aprobación de salteo).
        """
        from listado_inspeccion.models import MaterialInspec, ColaInspeccion
        from listado_inspeccion.views_inspeccion import evaluar_skiplot_lote_ajax, aprobar_skiplot_lote_ajax
        from reportes.models import RegistroInspeccion
        from django.contrib.auth.models import User
        from django.contrib.messages.storage.fallback import FallbackStorage

        user = User.objects.create_user(username='auditor_skiplot_test')
        user.is_superuser = True
        user.save()
        rf = RequestFactory()

        mat = MaterialInspec.objects.create(
            Item="TEST-SKIPLOT-01",
            Supplier="PROVEEDOR INDUSTRIAL TEST",
            qty=200,
            tipo=10,
            UOm="Each"
        )

        # 1. Caso CALIFICANDO: Debe responder con inspección requerida
        self.partprov.estado_skiplot = ESTADO_CALIFICANDO
        self.partprov.save()

        req_eval1 = rf.post('/listado-inspeccion/inspeccion/evaluar-skiplot/', {
            'id_principal': mat.id,
            'lote': 'LOTE-12345',
            'uom': 'Piezas'
        })
        req_eval1.user = user
        setattr(req_eval1, 'session', {})
        setattr(req_eval1, '_messages', FallbackStorage(req_eval1))
        res1 = evaluar_skiplot_lote_ajax(req_eval1)
        self.assertEqual(res1.status_code, 200)
        data1 = json.loads(res1.content)
        self.assertFalse(data1['es_skiplot'])
        self.assertEqual(data1['decision'], DECISION_INSPECCIONAR)

        # 2. Caso SKIP_LOT activo con salteo probabilístico garantizado (frecuencia = 0.0)
        self.partprov.estado_skiplot = ESTADO_SKIP_LOT
        self.partprov.frecuencia_auditoria_limite = Decimal('0.0000')
        self.partprov.save()

        req_eval2 = rf.post('/listado-inspeccion/inspeccion/evaluar-skiplot/', {
            'id_principal': mat.id,
            'lote': 'LOTE-12345',
            'uom': 'Piezas'
        })
        req_eval2.user = user
        setattr(req_eval2, 'session', {})
        setattr(req_eval2, '_messages', FallbackStorage(req_eval2))
        res2 = evaluar_skiplot_lote_ajax(req_eval2)
        self.assertEqual(res2.status_code, 200)
        data2 = json.loads(res2.content)
        self.assertTrue(data2['es_skiplot'])
        self.assertEqual(data2['decision'], DECISION_SALTAR)

        # 3. Caso Aprobación Directa Skip-Lot
        req_aprob = rf.post('/listado-inspeccion/inspeccion/aprobar-skiplot/', {
            'id_principal': mat.id,
            'lote': 'LOTE-12345',
            'uom': 'Piezas'
        })
        req_aprob.user = user
        setattr(req_aprob, 'session', {})
        setattr(req_aprob, '_messages', FallbackStorage(req_aprob))

        res_aprob = aprobar_skiplot_lote_ajax(req_aprob)
        self.assertEqual(res_aprob.status_code, 200)
        data_aprob = json.loads(res_aprob.content)
        self.assertEqual(data_aprob['status'], 'success')

        # Verificar que el registro se creó en RegistroInspeccion con ACEPTADO y SKIPLOT
        reg = RegistroInspeccion.objects.filter(num_parte="TEST-SKIPLOT-01", lote=12345).first()
        self.assertIsNotNone(reg)
        self.assertEqual(reg.estado, "ACEPTADO")
        self.assertEqual(reg.descripcion, "SKIPLOT")

        # Verificar que se eliminó el material de la cola
        self.assertFalse(MaterialInspec.objects.filter(id=mat.id).exists())

    def test_12_persistencia_recarga_f5_y_descarte_skiplot(self):
        """
        Prueba la lógica de persistencia ante recarga F5 y la opción de descartar
        voluntariamente el salteo para auditar físicamente de forma manual.
        """
        from listado_inspeccion.views_inspeccion import descartar_skiplot_ajax, evaluar_skiplot_lote_ajax
        from listado_inspeccion.models import MaterialInspec, ColaInspeccion
        from django.contrib.auth.models import User, Permission

        self.partprov.estado_skiplot = ESTADO_SKIP_LOT
        self.partprov.frecuencia_auditoria_limite = Decimal('0.0000')
        self.partprov.save()

        mat = MaterialInspec.objects.create(
            Item="TEST-SKIPLOT-01",
            Supplier=self.partprov.proveedor,
            qty=200,
            tipo=10,
            UOm="Piezas"
        )
        cola = ColaInspeccion.objects.create(
            material=mat,
            num_parte="TEST-SKIPLOT-01",
            cantidad_confirmada=200,
            estado='PENDIENTE'
        )

        user = User.objects.create_user(username="auditor_f5", password="password")
        user.is_superuser = True
        user.save()

        rf = RequestFactory()

        # 1. Auditor ingresa lote y UOM
        req_eval = rf.post('/listado-inspeccion/inspeccion/evaluar-skiplot/', {
            'id_principal': mat.id,
            'lote': 'LOTE-F5-8899',
            'uom': 'Piezas'
        })
        req_eval.user = user
        session_mock = {}
        setattr(req_eval, 'session', session_mock)

        res_eval = evaluar_skiplot_lote_ajax(req_eval)
        self.assertEqual(res_eval.status_code, 200)

        # Verificar que la sesión registró el lote y skiplot_activo
        str_id = str(mat.id)
        self.assertIn(str_id, session_mock.get('inspecciones_proceso', {}))
        self.assertEqual(session_mock['inspecciones_proceso'][str_id]['lote'], 'LOTE-F5-8899')
        self.assertTrue(session_mock['inspecciones_proceso'][str_id].get('skiplot_activo'))
        self.assertFalse(session_mock['inspecciones_proceso'][str_id].get('skiplot_descartado'))

        # 2. Descartar voluntariamente el salteo (auditar de todas formas)
        req_desc = rf.post('/listado-inspeccion/inspeccion/descartar-skiplot/', {
            'id_principal': mat.id,
        })
        req_desc.user = user
        setattr(req_desc, 'session', session_mock)

        res_desc = descartar_skiplot_ajax(req_desc)
        self.assertEqual(res_desc.status_code, 200)
        data_desc = json.loads(res_desc.content)
        self.assertTrue(data_desc.get('descartado'))

        # Verificar que la sesión actualizó skiplot_descartado = True
        self.assertTrue(session_mock['inspecciones_proceso'][str_id].get('skiplot_descartado'))
        self.assertFalse(session_mock['inspecciones_proceso'][str_id].get('skiplot_activo'))

    def test_13_lote_inspeccionado_no_se_guarda_como_skiplot(self):
        """
        Verifica que al guardar el cierre de una inspección normal/manual (guardar_cierre_lote_ajax),
        el lote NO se guarde con descripción 'SKIPLOT', incluso si el número de parte
        tiene el protocolo Skip-Lot habilitado (por ejemplo, en fase CALIFICANDO o auditoría sorpresa).
        El texto 'SKIPLOT' solo debe registrarse cuando la inspección es efectivamente saltada
        vía aprobar_skiplot_lote_ajax.
        """
        from listado_inspeccion.views_inspeccion import guardar_cierre_lote_ajax
        from listado_inspeccion.models import MaterialInspec, ColaInspeccion
        from reportes.models import RegistroInspeccion
        from django.contrib.auth.models import User

        # Asegurar que el número de parte tiene skip-lot habilitado
        self.partprov.skip_lot_habilitado = True
        self.partprov.estado_skiplot = ESTADO_CALIFICANDO
        self.partprov.save()

        user = User.objects.create_user(username="auditor_inspeccion_real", password="password")
        user.is_superuser = True
        user.save()

        mat = MaterialInspec.objects.create(
            Item="TEST-SKIPLOT-01",
            Supplier=self.partprov.proveedor,
            qty=350,
            tipo=10,
            UOm="Each"
        )
        ColaInspeccion.objects.create(
            material=mat,
            num_parte="TEST-SKIPLOT-01",
            cantidad_confirmada=350,
            estado='PENDIENTE'
        )

        rf = RequestFactory()
        req_cierre = rf.post('/listado-inspeccion/inspeccion/guardar-cierre/', {
            'id_principal': mat.id,
            'lote': '998877',
            'estado': 'ACEPTADO',
            'muestra_medible': 5,
            'muestra_visual': 5,
            'comentarios': ''
        })
        req_cierre.user = user
        setattr(req_cierre, 'session', {})

        res_cierre = guardar_cierre_lote_ajax(req_cierre)
        self.assertEqual(res_cierre.status_code, 200)

        # Verificar que el registro generado NO tenga 'SKIPLOT' en la descripción
        reg = RegistroInspeccion.objects.filter(num_parte="TEST-SKIPLOT-01", lote="998877").first()
        self.assertIsNotNone(reg)
        self.assertEqual(reg.estado, "ACEPTADO")
        self.assertNotEqual(reg.descripcion, "SKIPLOT")
        self.assertEqual(reg.descripcion, "")
        self.assertEqual(reg.muestra_medible, 5)
        self.assertEqual(reg.muestra_visual, 5)


