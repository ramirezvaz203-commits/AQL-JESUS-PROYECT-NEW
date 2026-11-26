
"""
=============================================================================
PRUEBAS UNITARIAS: LISTADO, PRIORIDADES E INSPECCIÓN AQL (listado_inspeccion)
=============================================================================
Valida el filtrado exclusivo de planta Reynosa (tipo = 10), el ordenamiento
prioritario (Urgentes = 1 y FIFO), la persistencia compartida multiusuario
en `ColaInspeccion`, la baja de `MaterialInspec` al concluir dictamen y la
recuperación de estado Skip-Lot.
=============================================================================
"""

from datetime import timedelta
from django.test import TestCase, Client, RequestFactory
from django.contrib.auth.models import User, Permission
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch
from listado_inspeccion.models import (
    MaterialInspec,
    ColaInspeccion,
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
)
from reportes.models import RegistroInspeccion


class ListadoInspeccionTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        from django.db import connection
        with connection.schema_editor() as editor:
            for modelo in [tblrec_catalogonp, tblrec_partprov, tblrec_caracteristicas, MaterialInspec, RegistroInspeccion, ColaInspeccion]:
                try:
                    editor.create_model(modelo)
                except Exception:
                    pass
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        from django.db import connection
        with connection.schema_editor() as editor:
            for modelo in [RegistroInspeccion, ColaInspeccion, MaterialInspec, tblrec_caracteristicas, tblrec_partprov, tblrec_catalogonp]:
                try:
                    editor.delete_model(modelo)
                except Exception:
                    pass
        super().tearDownClass()

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='auditor_test', password='password123')
        # Asignar permiso de acceso a listado y activar
        perm_listado = Permission.objects.filter(codename='acceso_listado').first()
        perm_activar = Permission.objects.filter(codename='acceso_activar').first()
        if perm_listado:
            self.user.user_permissions.add(perm_listado)
        if perm_activar:
            self.user.user_permissions.add(perm_activar)
        self.user.is_superuser = True
        self.user.save()
        self.client.force_login(self.user)

        # Base time
        ahora = timezone.now()

        # Material 1: Reynosa (tipo=10), Normal (Prioridad=2), Fecha más antigua
        self.mat_reynosa_normal_viejo = MaterialInspec.objects.create(
            id=101,
            Item='PARTE-REY-NORM-1',
            qty=100,
            Supplier='PROV1',
            DateT=ahora - timedelta(days=2),
            Prioridad=2,
            UOm='Each',
            s_transaction='Receive',
            tipo=10,
            fecha=ahora - timedelta(days=2)
        )

        # Material 2: Reynosa (tipo=10), Urgente (Prioridad=1), Fecha más reciente
        self.mat_reynosa_urgente = MaterialInspec.objects.create(
            id=102,
            Item='PARTE-REY-URG',
            qty=50,
            Supplier='PROV2',
            DateT=ahora - timedelta(days=1),
            Prioridad=1,
            UOm='Each',
            s_transaction='Receive',
            tipo=10,
            fecha=ahora - timedelta(days=1)
        )

        # Material 3: Reynosa (tipo=10), Normal (Prioridad=2), Fecha más reciente
        self.mat_reynosa_normal_nuevo = MaterialInspec.objects.create(
            id=103,
            Item='PARTE-REY-NORM-2',
            qty=75,
            Supplier='PROV3',
            DateT=ahora,
            Prioridad=2,
            UOm='Each',
            s_transaction='Receive',
            tipo=10,
            fecha=ahora
        )

        # Material 4: Embraco Monterrey (tipo=20), Urgente (Prioridad=1)
        self.mat_embraco = MaterialInspec.objects.create(
            id=104,
            Item='PARTE-EMBRACO',
            qty=200,
            Supplier='PROV4',
            DateT=ahora - timedelta(days=5),
            Prioridad=1,
            UOm='Each',
            s_transaction='Receive',
            tipo=20,
            fecha=ahora - timedelta(days=5)
        )

    def test_01_solo_numeros_de_parte_reynosa_tipo_10(self):
        """Verifica que en el listado SOLO aparezcan números de parte con tipo=10 (Reynosa)."""
        response = self.client.get(reverse('listado_inspeccion:listado'))
        self.assertEqual(response.status_code, 200)

        registros = list(response.context['registros'])
        items_en_listado = [r.Item for r in registros]

        # Deben estar los materiales de Reynosa (tipo=10)
        self.assertIn('PARTE-REY-URG', items_en_listado)
        self.assertIn('PARTE-REY-NORM-1', items_en_listado)
        self.assertIn('PARTE-REY-NORM-2', items_en_listado)

        # NO debe estar el material de Embraco Monterrey (tipo=20)
        self.assertNotIn('PARTE-EMBRACO', items_en_listado)
        for r in registros:
            self.assertEqual(r.tipo, 10)

    def test_02_material_urgente_al_principio_del_listado(self):
        """Verifica que el material urgente (Prioridad=1) aparezca al principio de la lista, y el resto por fecha."""
        response = self.client.get(reverse('listado_inspeccion:listado'))
        self.assertEqual(response.status_code, 200)

        registros = list(response.context['registros'])
        self.assertEqual(len(registros), 3)

        # El primero debe ser el urgente
        self.assertEqual(registros[0].Item, 'PARTE-REY-URG')
        self.assertEqual(registros[0].Prioridad, 1)

        # Los siguientes son normales (Prioridad=2), ordenados por fecha ascendente (FIFO)
        self.assertEqual(registros[1].Item, 'PARTE-REY-NORM-1')
        self.assertEqual(registros[2].Item, 'PARTE-REY-NORM-2')

    def test_03_auditor_verifica_y_material_desaparece_del_listado(self):
        """Verifica que cuando el auditor verifica el material (POST), desaparece del listado."""
        # 1. Auditor verifica PARTE-REY-URG (id=102)
        post_data = {
            'item_id': '102',
            'fecha_auditor': '102626',
            'cantidad_auditor': '50',
        }
        post_response = self.client.post(
            reverse('listado_inspeccion:listado'),
            post_data,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(post_response.status_code, 200)
        self.assertEqual(post_response.json()['status'], 'success')

        # 2. El listado ahora NO debe mostrar PARTE-REY-URG
        get_response = self.client.get(reverse('listado_inspeccion:listado'))
        registros_despues = list(get_response.context['registros'])
        items_restantes = [r.Item for r in registros_despues]

        self.assertNotIn('PARTE-REY-URG', items_restantes)
        self.assertIn('PARTE-REY-NORM-1', items_restantes)
        self.assertIn('PARTE-REY-NORM-2', items_restantes)

        # 3. Y en prioridades asignadas SÍ debe figurar
        prio_response = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(prio_response.status_code, 200)
        pendientes = prio_response.context['inspecciones_pendientes']
        self.assertEqual(len(pendientes), 1)
        self.assertEqual(pendientes[0]['Item'], 'PARTE-REY-URG')

    def test_04_cierre_lote_elimina_materialinspec_definitivamente(self):
        """Verifica que al concluir la inspección (cierre de lote), el material se elimine de MaterialInspec."""
        # 1. Simular auditoría en sesión
        session = self.client.session
        session['items_auditados'] = {
            '102': {
                'FM_LPN': '102626',
                'SubT_Car': 50,
                'IdSubItem': 999111
            }
        }
        session.save()

        # 2. Concluir inspección vía guardar_cierre_lote_ajax
        cierre_data = {
            'id_principal': '102',
            'lote': '102626',
            'estado': 'ACEPTADO',
            'comentarios': 'Lote conforme C=0'
        }
        cierre_response = self.client.post(
            reverse('listado_inspeccion:guardar_cierre'),
            cierre_data
        )
        self.assertEqual(cierre_response.status_code, 200)

        # 3. Verificar que se haya creado en RegistroInspeccion
        self.assertTrue(RegistroInspeccion.objects.filter(num_parte='PARTE-REY-URG').exists())

        # 4. Verificar que se haya eliminado de MaterialInspec
        self.assertFalse(MaterialInspec.objects.filter(pk=102).exists())

    def test_05_independencia_total_de_sesion_multiusuario(self):
        """
        Verifica la independencia total de sesiones entre diferentes auditores / terminales:
        1. Auditor A confirma un material (id=101, PARTE-REY-NORM-1) en el listado.
        2. Auditor B (otra sesión y otro navegador) accede al listado: el ítem NO aparece.
        3. Auditor B accede a prioridades: el ítem SÍ aparece en la cola compartida.
        4. Auditor B concluye la inspección y guarda el cierre.
        5. Ni Auditor A ni Auditor B ven el ítem en el listado ni en prioridades.
        """
        # Crear segundo usuario (Auditor B)
        user_b = User.objects.create_user(username='auditor_b', password='password123')
        perm_listado = Permission.objects.filter(codename='acceso_listado').first()
        perm_activar = Permission.objects.filter(codename='acceso_activar').first()
        if perm_listado:
            user_b.user_permissions.add(perm_listado)
        if perm_activar:
            user_b.user_permissions.add(perm_activar)
        user_b.is_superuser = True
        user_b.save()

        # Cliente B (sesión HTTP totalmente independiente de self.client)
        client_b = Client()
        client_b.force_login(user_b)

        # 1. Auditor A confirma material 101 en el listado
        post_data = {
            'item_id': '101',
            'fecha_auditor': '102726',
            'cantidad_auditor': '100',
        }
        res_a = self.client.post(
            reverse('listado_inspeccion:listado'),
            post_data,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(res_a.status_code, 200)

        # Verificar que se persistió en la tabla compartida ColaInspeccion
        cola_obj = ColaInspeccion.objects.filter(material_id=101).first()
        self.assertIsNotNone(cola_obj)
        self.assertEqual(cola_obj.num_parte, 'PARTE-REY-NORM-1')
        self.assertEqual(cola_obj.cantidad_confirmada, 100)

        # 2. Auditor B consulta el listado: NO debe aparecer el material 101
        res_listado_b = client_b.get(reverse('listado_inspeccion:listado'))
        self.assertEqual(res_listado_b.status_code, 200)
        items_listado_b = [r.Item for r in res_listado_b.context['registros']]
        self.assertNotIn('PARTE-REY-NORM-1', items_listado_b)

        # 3. Auditor B consulta prioridades: SÍ debe aparecer en su cola de trabajo
        res_prio_b = client_b.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(res_prio_b.status_code, 200)
        items_prio_b = [p['Item'] for p in res_prio_b.context['inspecciones_pendientes']]
        self.assertIn('PARTE-REY-NORM-1', items_prio_b)

        # 4. Auditor B concluye y registra la inspección
        cierre_data = {
            'id_principal': '101',
            'lote': '102726',
            'estado': 'ACEPTADO',
            'comentarios': 'Inspección completada por Auditor B'
        }
        res_cierre_b = client_b.post(
            reverse('listado_inspeccion:guardar_cierre'),
            cierre_data
        )
        self.assertEqual(res_cierre_b.status_code, 200)

        # 5. Verificación de eliminación completa en cola y base operativa
        self.assertFalse(MaterialInspec.objects.filter(pk=101).exists())
        self.assertFalse(ColaInspeccion.objects.filter(material_id=101).exists())
        self.assertTrue(RegistroInspeccion.objects.filter(num_parte='PARTE-REY-NORM-1').exists())

        # 6. Comprobar que NINGUNO de los dos auditores ve el ítem ni en listado ni en prioridades
        # Auditor A:
        res_listado_final_a = self.client.get(reverse('listado_inspeccion:listado'))
        self.assertNotIn('PARTE-REY-NORM-1', [r.Item for r in res_listado_final_a.context['registros']])
        res_prio_final_a = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertNotIn('PARTE-REY-NORM-1', [p['Item'] for p in res_prio_final_a.context['inspecciones_pendientes']])

        # Auditor B:
        res_listado_final_b = client_b.get(reverse('listado_inspeccion:listado'))
        self.assertNotIn('PARTE-REY-NORM-1', [r.Item for r in res_listado_final_b.context['registros']])
        res_prio_final_b = client_b.get(reverse('listado_inspeccion:prioridades'))
        self.assertNotIn('PARTE-REY-NORM-1', [p['Item'] for p in res_prio_final_b.context['inspecciones_pendientes']])

    def test_06_aviso_de_recuperacion_skiplot_se_muestra_una_vez(self):
        from listado_inspeccion.views_inspeccion import inspeccion_view

        catalogo = tblrec_catalogonp.objects.create(num_parte='PARTE-REY-NORM-1')
        tblrec_partprov.objects.create(
            num_parte=catalogo,
            proveedor='PROV1',
            aql_actual_medible=1.0,
            aql_actual_visual=1.0,
            skip_lot_habilitado=True,
            estado_skiplot='SKIP_LOT',
        )

        session = self.client.session
        session['inspecciones_proceso'] = {
            '101': {
                'lote': '301026',
                'uom': 'Piezas',
                'skiplot_activo': True,
                'skiplot_descartado': False,
            }
        }
        session.save()

        resultado = {
            'decision': 'SALTAR',
            'estado_skiplot': 'SKIP_LOT',
            'motivo': 'Skip-Lot activo.',
            'skip_lot_habilitado': True,
        }
        class CaracteristicasVacias(list):
            def order_by(self, *args):
                return self

            def exists(self):
                return False

        with patch('adm_numeros.services_skiplot.evaluar_lote_skiplot', return_value=resultado), \
                patch('listado_inspeccion.views_inspeccion.tblrec_caracteristicas.objects.filter', return_value=CaracteristicasVacias()):
            factory = RequestFactory()
            request = factory.get(reverse('listado_inspeccion:inspeccion', args=[101]))
            request.user = self.user
            request.session = session
            primera_visita = inspeccion_view(request, 101)

            request = factory.get(reverse('listado_inspeccion:inspeccion', args=[101]))
            request.user = self.user
            request.session = session
            segunda_visita = inspeccion_view(request, 101)

        self.assertEqual(primera_visita.status_code, 200)
        self.assertIn(b'"recuperado": true', primera_visita.content)
        self.assertEqual(segunda_visita.status_code, 200)
        self.assertIn(b'"decision": "SALTAR"', segunda_visita.content)
        self.assertIn(b'"recuperado": false', segunda_visita.content)

    def test_07_cierre_lote_alfanumerico(self):
        """
        Verifica que se puedan registrar lotes con caracteres alfanuméricos y texto
        (por ejemplo 'ww' o 'LOT-2026-X') en tblrec_registros sin errores.
        """
        cierre_data = {
            'id_principal': '103',
            'lote': 'ww',
            'estado': 'ACEPTADO',
            'comentarios': 'Cierre de lote con identificador alfanumérico'
        }
        cierre_response = self.client.post(
            reverse('listado_inspeccion:guardar_cierre'),
            cierre_data
        )
        self.assertEqual(cierre_response.status_code, 200)
        data = cierre_response.json()
        self.assertEqual(data.get('status'), 'success')

        # Verificar que se persistió como texto alfanumérico en RegistroInspeccion
        reg = RegistroInspeccion.objects.filter(num_parte='PARTE-REY-NORM-2').first()
        self.assertIsNotNone(reg)
        self.assertEqual(reg.lote, 'ww')

    def test_08_evaluar_y_corregir_lectura_error_dedo(self):
        """
        Verifica el registro de lecturas individuales de piezas y el flujo de corrección
        por error de dedo, descontando el defecto de los contadores cuando se subsana.
        """
        np_obj, _ = tblrec_catalogonp.objects.get_or_create(
            num_parte='PARTE-REY-NORM-2',
            defaults={'descripcion': 'COMPONENTE TEST'}
        )
        carac = tblrec_caracteristicas.objects.create(
            num_parte=np_obj,
            caracteristica='0.506',
            categoria='MEDIBLE',
            mas=0.508,
            menos=None,
            met_inspeccion='PIN GAGE'
        )
        item_cola_ini = ColaInspeccion.objects.create(
            material_id_orig=103,
            material=self.mat_reynosa_normal_nuevo,
            num_parte='PARTE-REY-NORM-2',
            estado='EN_PROCESO'
        )

        # 1. Registrar lectura rechazada (fuera de límites [0.506, 0.508])
        eval_resp = self.client.post(
            reverse('listado_inspeccion:evaluar_medicion'),
            {
                'id_principal': '103',
                'caracteristica_id': str(carac.id_caracteristica),
                'valor_capturado': '0.504',
                'pieza_num': '1'
            }
        )
        self.assertEqual(eval_resp.status_code, 200)
        data_eval = eval_resp.json()
        self.assertEqual(data_eval['status'], 'success')
        self.assertEqual(data_eval['resultado'], 'rechazada')
        self.assertEqual(data_eval['malos_medibles'], 1)
        self.assertEqual(data_eval['lectura']['especificacion'], '0.506 +0.508')

        # 2. Corregir lectura por error de dedo a 0.507 (conforme)
        corr_resp = self.client.post(
            reverse('listado_inspeccion:corregir_lectura'),
            {
                'id_principal': '103',
                'caracteristica_id': str(carac.id_caracteristica),
                'pieza_num': '1',
                'nuevo_valor': '0.507'
            }
        )
        self.assertEqual(corr_resp.status_code, 200)
        data_corr = corr_resp.json()
        self.assertEqual(data_corr['status'], 'success')
        self.assertEqual(data_corr['resultado'], 'aceptada')
        self.assertTrue(data_corr['descontado'])
        self.assertEqual(data_corr['malos_medibles'], 0)

        # 3. Comprobar que en ColaInspeccion se persistió la corrección
        item_cola = ColaInspeccion.objects.filter(material_id_orig=103).first()
        self.assertIsNotNone(item_cola)
        self.assertEqual(item_cola.malos_medibles, 0)
        self.assertEqual(len(item_cola.lecturas_detalle), 1)
        self.assertEqual(item_cola.lecturas_detalle[0]['resultado'], 'aceptada')
        self.assertEqual(item_cola.lecturas_detalle[0]['valor_capturado'], '0.507')
        self.assertTrue(item_cola.lecturas_detalle[0]['corregido'])

    def test_09_alerta_roja_casilla_adm_numparte(self):
        """
        Verifica que la alerta roja en la estación de inspección y cola de prioridades
        se active cuando la casilla 'alerta_calidad' esté habilitada en adm_numparte,
        y desaparezca cuando se desactive la casilla.
        """
        np_alerta = 'PARTE-ALERTA-CASILLA'
        cat_obj, _ = tblrec_catalogonp.objects.get_or_create(
            num_parte=np_alerta,
            defaults={'descripcion': 'COMPONENTE EN ALERTA DE CALIDAD', 'alerta_calidad': True}
        )
        cat_obj.alerta_calidad = True
        cat_obj.save()

        mat_alerta = MaterialInspec.objects.create(
            Item=np_alerta,
            Supplier='PROVEEDOR-ALERTA',
            qty=50,
            UOm='Each',
            tipo=10,
            DateT=timezone.now(),
            Prioridad=2
        )
        ColaInspeccion.objects.create(
            material_id_orig=mat_alerta.id,
            material=mat_alerta,
            num_parte=np_alerta,
            estado='PENDIENTE'
        )

        # 1. Consultar inspección y prioridades con alerta_calidad = True
        resp_insp = self.client.get(reverse('listado_inspeccion:inspeccion', args=[mat_alerta.id]))
        self.assertEqual(resp_insp.status_code, 200)
        self.assertTrue(resp_insp.context['tiene_rechazo_previo'])
        self.assertContains(resp_insp, 'pill-np-alerta')
        self.assertContains(resp_insp, 'badge-alerta-topbar')

        resp_prio = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(resp_prio.status_code, 200)
        self.assertContains(resp_prio, 'badge-alerta-rechazo-tabla')

        # 2. Desactivar casilla (alerta_calidad = False) y verificar que desaparece la alerta
        cat_obj.alerta_calidad = False
        cat_obj.save()

        resp_insp2 = self.client.get(reverse('listado_inspeccion:inspeccion', args=[mat_alerta.id]))
        self.assertEqual(resp_insp2.status_code, 200)
        self.assertFalse(resp_insp2.context['tiene_rechazo_previo'])
        self.assertNotContains(resp_insp2, 'pill-np-alerta')
        self.assertNotContains(resp_insp2, 'badge-alerta-topbar')

        resp_prio2 = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(resp_prio2.status_code, 200)
        self.assertNotContains(resp_prio2, 'badge-alerta-rechazo-tabla')

    def test_10_linea_roja_caracteristica_con_rechazos(self):
        """
        Verifica que las características inspeccionadas con piezas rechazadas
        se identifiquen en el contexto con 'caracteristicas_con_rechazo' y se marquen
        con la clase 'con-rechazo', badge 'badge-evaluada-rechazo' y botón de tabla resaltado.
        """
        np_obj, _ = tblrec_catalogonp.objects.get_or_create(
            num_parte='PARTE-LINEA-ROJA',
            defaults={'descripcion': 'COMPONENTE PRUEBA LINEA ROJA'}
        )
        carac_buena = tblrec_caracteristicas.objects.create(
            num_parte=np_obj,
            caracteristica='DIM-1',
            categoria='MEDIBLE',
            mas=0.1,
            menos=0.1,
            met_inspeccion='VERNIER'
        )
        carac_mala = tblrec_caracteristicas.objects.create(
            num_parte=np_obj,
            caracteristica='VIS-RECHAZADA',
            categoria='VISUAL',
            met_inspeccion='VISUAL'
        )
        mat = MaterialInspec.objects.create(
            Item='PARTE-LINEA-ROJA',
            Supplier='PROV-ROJO',
            qty=20,
            UOm='Each',
            tipo=10,
            DateT=timezone.now(),
            Prioridad=1
        )
        ColaInspeccion.objects.create(
            material_id_orig=mat.id,
            material=mat,
            num_parte='PARTE-LINEA-ROJA',
            estado='EN_PROCESO',
            caracteristicas_evaluadas=[str(carac_buena.id_caracteristica), str(carac_mala.id_caracteristica)],
            lecturas_detalle=[
                {
                    'id': 'lec-1',
                    'pieza_num': 1,
                    'caracteristica_id': str(carac_buena.id_caracteristica),
                    'caracteristica_nombre': 'DIM-1',
                    'resultado': 'aceptada',
                    'valor_capturado': '10.0'
                },
                {
                    'id': 'lec-2',
                    'pieza_num': 1,
                    'caracteristica_id': str(carac_mala.id_caracteristica),
                    'caracteristica_nombre': 'VIS-RECHAZADA',
                    'resultado': 'rechazada',
                    'valor_capturado': 'malo'
                }
            ]
        )

        resp = self.client.get(reverse('listado_inspeccion:inspeccion', args=[mat.id]))
        self.assertEqual(resp.status_code, 200)

        # Verificar contexto
        self.assertIn(str(carac_mala.id_caracteristica), resp.context['caracteristicas_con_rechazo'])
        self.assertNotIn(str(carac_buena.id_caracteristica), resp.context['caracteristicas_con_rechazo'])

        # Verificar renderizado en HTML:
        # carac_mala debe tener clase 'con-rechazo' y badge 'badge-evaluada-rechazo'
        self.assertContains(resp, 'con-rechazo')
        self.assertContains(resp, 'badge-evaluada-rechazo')
        self.assertContains(resp, 'badge-evaluada-ok')
        self.assertContains(resp, 'btn-ver-tabla-caract')

    def test_11_prioridades_marca_inspecciones_iniciadas(self):
        """
        Verifica que en la cola de prioridades asignadas se identifiquen las inspecciones
        que ya tienen al menos una característica evaluada (data-iniciada="1") frente a
        las que aún no tienen ninguna característica evaluada (data-iniciada="0").
        """
        ColaInspeccion.objects.create(
            material_id_orig=self.mat_reynosa_normal_viejo.id,
            material=self.mat_reynosa_normal_viejo,
            num_parte=self.mat_reynosa_normal_viejo.Item,
            estado='EN_PROCESO',
            caracteristicas_evaluadas=['101'],
        )
        ColaInspeccion.objects.create(
            material_id_orig=self.mat_reynosa_urgente.id,
            material=self.mat_reynosa_urgente,
            num_parte=self.mat_reynosa_urgente.Item,
            estado='EN_PROCESO',
            caracteristicas_evaluadas=[],
        )

        resp = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(resp.status_code, 200)

        pendientes = {p['IdPrincipal']: p for p in resp.context['inspecciones_pendientes']}
        self.assertTrue(pendientes[self.mat_reynosa_normal_viejo.id]['InspeccionIniciada'])
        self.assertEqual(pendientes[self.mat_reynosa_normal_viejo.id]['CaracteristicasEvaluadasCount'], 1)
        self.assertFalse(pendientes[self.mat_reynosa_urgente.id]['InspeccionIniciada'])
        self.assertEqual(pendientes[self.mat_reynosa_urgente.id]['CaracteristicasEvaluadasCount'], 0)

        self.assertContains(resp, 'data-iniciada="1"')
        self.assertContains(resp, 'data-iniciada="0"')

    def test_12_auditor_responsable_muestra_primer_nombre_y_apellido(self):
        """
        Verifica que en el input readonly de Auditor Responsable aparezca el
        primer nombre y primer apellido del usuario autenticado (con respaldo a username).
        """
        ColaInspeccion.objects.create(
            material_id_orig=self.mat_reynosa_normal_viejo.id,
            material=self.mat_reynosa_normal_viejo,
            num_parte=self.mat_reynosa_normal_viejo.Item,
            estado='EN_PROCESO',
        )
        self.user.first_name = 'María Fernanda'
        self.user.last_name = 'González Ruiz'
        self.user.save(update_fields=['first_name', 'last_name'])

        resp = self.client.get(reverse('listado_inspeccion:inspeccion', args=[self.mat_reynosa_normal_viejo.id]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['auditor'], 'María González')
        self.assertContains(resp, 'value="María González"')

    def test_13_no_abrir_modal_skiplot_si_inspeccion_iniciada_con_caracteristica_analizada(self):
        """
        Verifica que si un componente con Skip-Lot habilitado ya inició inspección
        y tiene al menos una característica evaluada o con lecturas registradas y quedó
        pendiente, al volver a entrar no se abra ni dispare el modal de Skip-Lot.
        """
        catalogo = tblrec_catalogonp.objects.create(num_parte='PARTE-REY-NORM-1')
        tblrec_partprov.objects.create(
            num_parte=catalogo,
            proveedor='PROV1',
            aql_actual_medible=1.0,
            aql_actual_visual=1.0,
            skip_lot_habilitado=True,
            estado_skiplot='SKIP_LOT',
            lotes_consecutivos_aprobados=1,
        )
        carac = tblrec_caracteristicas.objects.create(
            num_parte=catalogo,
            caracteristica='DIM-SKIPLOT',
            categoria='MEDIBLE',
            mas=0.1,
            menos=0.1,
            met_inspeccion='VERNIER'
        )
        ColaInspeccion.objects.create(
            material_id_orig=self.mat_reynosa_normal_viejo.id,
            material=self.mat_reynosa_normal_viejo,
            num_parte='PARTE-REY-NORM-1',
            estado='EN_PROCESO',
            lote_capturado='LOTE-PEND-01',
            uom_capturado='Piezas',
            caracteristicas_evaluadas=[str(carac.id_caracteristica)],
        )

        # 1. Al reingresar en sesión limpia, resultado_skiplot debe forzar INSPECCIONAR (sin SALTAR)
        resp_insp = self.client.get(
            reverse('listado_inspeccion:inspeccion', args=[self.mat_reynosa_normal_viejo.id])
        )
        self.assertEqual(resp_insp.status_code, 200)
        resultado_sk = resp_insp.context['resultado_skiplot']
        self.assertIsNotNone(resultado_sk)
        self.assertEqual(resultado_sk['decision'], 'INSPECCIONAR')
        self.assertFalse(resultado_sk.get('recuperado', False))
        self.assertNotIn(b'"decision": "SALTAR"', resp_insp.content)

        # 2. Al evaluar Skip-Lot vía AJAX (por clic en característica o cambio de Lote/UOM), tampoco aplica salteo
        resp_eval = self.client.post(
            reverse('listado_inspeccion:evaluar_skiplot_lote'),
            {
                'id_principal': str(self.mat_reynosa_normal_viejo.id),
                'lote': 'LOTE-PEND-01',
                'uom': 'Piezas',
            }
        )
        self.assertEqual(resp_eval.status_code, 200)
        data_eval = resp_eval.json()
        self.assertFalse(data_eval['es_skiplot'])
        self.assertEqual(data_eval['decision'], 'INSPECCIONAR')

        # 3. Al actualizar proveedor vía AJAX tampoco devuelve SALTAR
        resp_prov = self.client.post(
            reverse('listado_inspeccion:actualizar_proveedor_lote'),
            {
                'id_principal': str(self.mat_reynosa_normal_viejo.id),
                'proveedor': 'PROV1',
            }
        )
        self.assertEqual(resp_prov.status_code, 200)
        data_prov = resp_prov.json()
        self.assertEqual(data_prov['skiplot']['decision'], 'INSPECCIONAR')

        # 4. Intentar aprobar por Skip-Lot debe ser rechazado mientras exista avance físico
        resp_aprobar = self.client.post(
            reverse('listado_inspeccion:aprobar_skiplot_lote'),
            {
                'id_principal': str(self.mat_reynosa_normal_viejo.id),
                'lote': 'LOTE-PEND-01',
                'uom': 'Piezas',
            }
        )
        self.assertEqual(resp_aprobar.status_code, 400)

        # 5. Si se reinicia la inspección a 0 desde el botón Reiniciar, vuelve a permitir Skip-Lot
        resp_reset = self.client.post(
            reverse('listado_inspeccion:reiniciar_inspeccion'),
            {'id_principal': str(self.mat_reynosa_normal_viejo.id)}
        )
        self.assertEqual(resp_reset.status_code, 200)

        resp_insp_post_reset = self.client.get(
            reverse('listado_inspeccion:inspeccion', args=[self.mat_reynosa_normal_viejo.id])
        )
        self.assertEqual(resp_insp_post_reset.status_code, 200)
        self.assertEqual(resp_insp_post_reset.context['resultado_skiplot']['decision'], 'SALTAR')

    def test_14_usuario_planta_20_ve_y_confirma_lotes_embraco_monterrey(self):
        """
        Verifica que una cuenta asignada a planta 20 (Embraco Monterrey) vea en el
        listado únicamente los lotes con tipo=20, pueda confirmarlos a ColaInspeccion
        y los vea aislados en la cola de prioridades sin mezclarse con planta 10.
        """
        user_mty = User.objects.create_user(username='auditor_mty', password='password123')
        perm_listado = Permission.objects.filter(codename='acceso_listado').first()
        perm_activar = Permission.objects.filter(codename='acceso_activar').first()
        if perm_listado:
            user_mty.user_permissions.add(perm_listado)
        if perm_activar:
            user_mty.user_permissions.add(perm_activar)
        user_mty.perfil.planta = 20
        user_mty.perfil.save()

        client_mty = Client()
        client_mty.force_login(user_mty)

        # 1. En el listado solo debe ver el material tipo=20 (PARTE-EMBRACO)
        resp_listado = client_mty.get(reverse('listado_inspeccion:listado'))
        self.assertEqual(resp_listado.status_code, 200)
        items_mty = [r.Item for r in resp_listado.context['registros']]
        self.assertEqual(items_mty, ['PARTE-EMBRACO'])

        # 2. Confirmar el lote de Embraco (id=104, tipo=20)
        resp_post = client_mty.post(
            reverse('listado_inspeccion:listado'),
            {
                'item_id': str(self.mat_embraco.id),
                'fecha_auditor': '112326',
                'cantidad_auditor': '200',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_post.status_code, 200)
        self.assertEqual(resp_post.json()['status'], 'success')
        self.assertTrue(ColaInspeccion.objects.filter(material_id=self.mat_embraco.id).exists())

        # 3. Tras confirmar, desaparece del listado de planta 20
        resp_listado_post = client_mty.get(reverse('listado_inspeccion:listado'))
        self.assertEqual(list(resp_listado_post.context['registros']), [])

        # 4. En prioridades de planta 20 aparece PARTE-EMBRACO, y en planta 10 NO aparece
        resp_prio_mty = client_mty.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(resp_prio_mty.status_code, 200)
        self.assertEqual(
            [p['Item'] for p in resp_prio_mty.context['inspecciones_pendientes']],
            ['PARTE-EMBRACO']
        )

        resp_prio_rey = self.client.get(reverse('listado_inspeccion:prioridades'))
        self.assertEqual(resp_prio_rey.status_code, 200)
        self.assertNotIn(
            'PARTE-EMBRACO',
            [p['Item'] for p in resp_prio_rey.context['inspecciones_pendientes']]
        )

        # 5. Al concluir la inspección en planta 20, RegistroInspeccion guarda planta=20
        resp_cierre = client_mty.post(
            reverse('listado_inspeccion:guardar_cierre'),
            {
                'id_principal': str(self.mat_embraco.id),
                'lote': 'LOTE-MTY-20',
                'estado': 'ACEPTADO',
                'comentarios': 'Cierre Embraco Mty',
            }
        )
        self.assertEqual(resp_cierre.status_code, 200)
        reg_mty = RegistroInspeccion.objects.filter(lote='LOTE-MTY-20').first()
        self.assertIsNotNone(reg_mty)
        self.assertEqual(reg_mty.planta, 20)
        self.assertIsNotNone(reg_mty.sub_id)
        self.assertGreaterEqual(reg_mty.sub_id, 100000)
        self.assertLessEqual(reg_mty.sub_id, 999999)

    def test_15_calculo_ppm_y_metricas_rechazo(self):
        """Valida las fórmulas estadísticas de PPM y porcentajes de rechazo C=0."""
        from listado_inspeccion.utils import calcular_ppm_y_porcentaje, calcular_metricas_rechazo

        ppm, porcentaje = calcular_ppm_y_porcentaje(1, 22, decimales=2)
        self.assertEqual(ppm, 45454.55)
        self.assertEqual(porcentaje, 4.55)
        self.assertEqual(calcular_ppm_y_porcentaje(5, 0), (0.0, 0.0))

        res = calcular_metricas_rechazo(
            malos_medibles=1,
            muestra_medible=22,
            malos_visuales=2,
            muestra_visual=40,
            decimales=2
        )
        self.assertEqual(res['ppm_medible'], 45454.55)
        self.assertEqual(res['ppm_visual'], 50000.0)
        self.assertEqual(res['ppm_total'], 48387.1)
        self.assertEqual(res['total_defectos'], 3)

    def test_16_evaluar_medicion_protege_nan_y_limites_nulos(self):
        """Verifica que valores no finitos (NaN/Inf) o características sin límites no provoquen excepciones."""
        np_obj, _ = tblrec_catalogonp.objects.get_or_create(
            num_parte='PARTE-REY-NORM-1',
            defaults={'descripcion': 'COMPONENTE EDGE'}
        )
        carac_sin_limites = tblrec_caracteristicas.objects.create(
            num_parte=np_obj,
            caracteristica='SIN_VALOR_NUM',
            categoria='MEDIBLE',
            met_inspeccion='VERNIER'
        )
        ColaInspeccion.objects.create(
            material_id_orig=self.mat_reynosa_normal_viejo.id,
            material=self.mat_reynosa_normal_viejo,
            num_parte='PARTE-REY-NORM-1',
            estado='EN_PROCESO'
        )

        for valor in ('NaN', 'inf', '1.0'):
            resp = self.client.post(
                reverse('listado_inspeccion:evaluar_medicion'),
                {
                    'id_principal': str(self.mat_reynosa_normal_viejo.id),
                    'caracteristica_id': str(carac_sin_limites.id_caracteristica),
                    'valor_capturado': valor,
                    'pieza_num': '1',
                }
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()['resultado'], 'rechazada')
