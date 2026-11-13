from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.urls import reverse
from reportes.models import RegistroInspeccion, DetalleInspeccion
from listado_inspeccion.views_inspeccion import _persistir_detalles_inspeccion
from main.views import asegurar_roles_y_permisos


class PermisosModificacionReportesTest(TestCase):
    def setUp(self):
        asegurar_roles_y_permisos()
        self.client = Client()

        # Crear grupo Gerente/Supervisor si no existe
        self.grupo_gerente, _ = Group.objects.get_or_create(name='Gerente/Supervisor')
        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')

        # Usuarios de prueba
        self.gerente = User.objects.create_user(username='GERENTE01', password='password123')
        self.gerente.groups.add(self.grupo_gerente)

        self.auditor = User.objects.create_user(username='AUDITOR01', password='password123')
        self.auditor.groups.add(self.grupo_auditor)

        # Registro de inspección de prueba
        self.registro = RegistroInspeccion.objects.create(
            fecha='2026-11-12',
            hora_inspeccion='09:00:00',
            lote='LOTE-TEST-001',
            num_parte='NP-100',
            proveedor='PROV-A',
            estado='ACEPTADO',
            inspector='AUDITOR01'
        )

        self.url_modificar_estado = reverse('reportes:modificar_estado')
        self.url_modificar_lote = reverse('reportes:modificar_lote')

    def test_auditor_no_puede_modificar_estado(self):
        self.client.login(username='AUDITOR01', password='password123')
        resp = self.client.post(
            self.url_modificar_estado,
            {
                'id_registro': self.registro.id_registro,
                'nuevo_estado': 'RECHAZADO',
                'motivo': 'Prueba auditor'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(resp.status_code, 403)
        data = resp.json()
        self.assertEqual(data.get('status'), 'error')
        self.registro.refresh_from_db()
        self.assertEqual(self.registro.estado, 'ACEPTADO')

    def test_auditor_no_puede_modificar_lote(self):
        self.client.login(username='AUDITOR01', password='password123')
        resp = self.client.post(
            self.url_modificar_lote,
            {
                'id_registro': self.registro.id_registro,
                'nuevo_lote': 'LOTE-MODIFICADO-AUDITOR'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(resp.status_code, 403)
        self.registro.refresh_from_db()
        self.assertEqual(self.registro.lote, 'LOTE-TEST-001')

    def test_gerente_puede_modificar_estado(self):
        self.client.login(username='GERENTE01', password='password123')
        resp = self.client.post(
            self.url_modificar_estado,
            {
                'id_registro': self.registro.id_registro,
                'nuevo_estado': 'RECHAZADO',
                'motivo': 'Defecto detectado por gerencia'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.registro.refresh_from_db()
        self.assertEqual(self.registro.estado, 'RECHAZADO')

    def test_gerente_puede_modificar_lote(self):
        self.client.login(username='GERENTE01', password='password123')
        resp = self.client.post(
            self.url_modificar_lote,
            {
                'id_registro': self.registro.id_registro,
                'nuevo_lote': 'LOTE-CORREGIDO-GERENTE'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.registro.refresh_from_db()
        self.assertEqual(self.registro.lote, 'LOTE-CORREGIDO-GERENTE')


class DetallesCaracteristicasReportesTest(TestCase):
    def setUp(self):
        asegurar_roles_y_permisos()
        self.client = Client()

        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        self.auditor = User.objects.create_user(username='AUDITOR_DET', password='password123')
        self.auditor.groups.add(self.grupo_auditor)

        self.usuario_sin_permiso = User.objects.create_user(username='SIN_PERM', password='password123')

        self.reg_ene = RegistroInspeccion.objects.create(
            fecha='2025-01-15',
            hora_inspeccion='10:00:00',
            lote='1361',
            num_parte='S257566360000',
            proveedor='PROVEEDOR ALPHA SA',
            estado='ACEPTADO',
            inspector='emdpet01'
        )
        self.reg_nov = RegistroInspeccion.objects.create(
            fecha='2026-11-12',
            hora_inspeccion='14:30:00',
            lote='LOTE-NOV-26',
            num_parte='S257566360000',
            proveedor='PROVEEDOR BETA SA',
            estado='ACEPTADO',
            inspector='ADMIN01'
        )

        # Característica medible en Enero 2025
        self.det_ene = DetalleInspeccion.objects.create(
            id_registro=self.reg_ene.id_registro,
            lote='1361',
            num_parte='S257566360000',
            proveedor='PROVEEDOR ALPHA SA',
            componente=1,
            caracteristica='6.035 + 0.015 - 0.015',
            lectura=6.02,
            intervaloini=6.02,
            intervalofin=6.05,
            met_inspeccion='VERNIER ALTURA',
            estado='Aceptado',
            fecha_registro=datetime(2025, 1, 15, 10, 0, tzinfo=dt_timezone.utc),
            inspector='emdpet01',
            estado_registro='ACEPTADO',
            descripcion=None,
        )
        # Característica visual en Noviembre 2026 (sin proveedor directo -> respaldado por RegistroInspeccion)
        self.det_nov = DetalleInspeccion.objects.create(
            id_registro=self.reg_nov.id_registro,
            lote='LOTE-NOV-26',
            num_parte='S257566360000',
            proveedor='',
            componente=0,
            caracteristica='+0.508-0.51',
            lectura=None,
            intervaloini=None,
            intervalofin=None,
            met_inspeccion='GO / NO GO',
            estado='BUENO',
            fecha_registro=datetime(2026, 11, 12, 14, 30, tzinfo=dt_timezone.utc),
            inspector='ADMIN01',
            estado_registro='ACEPTADO',
            descripcion='OK',
        )
        # Otro número de parte
        self.det_otra_parte = DetalleInspeccion.objects.create(
            id_registro=self.reg_nov.id_registro,
            lote='LOTE-OTRO',
            num_parte='OTRA-PARTE-999',
            proveedor='PROVEEDOR GAMMA',
            componente=1,
            caracteristica='SIN OXIDO',
            met_inspeccion='VISUAL',
            estado='BUENO',
            fecha_registro=datetime(2026, 11, 12, 15, 0, tzinfo=dt_timezone.utc),
            inspector='ADMIN01',
            estado_registro='ACEPTADO',
        )

        self.url_listado = reverse('reportes:listado')
        self.url_detalles = reverse('reportes:detalles_caracteristicas')
        self.url_exportar_detalles = reverse('reportes:exportar_detalles_excel')

    def test_vista_principal_incluye_elementos_ver_detalles(self):
        self.client.login(username='AUDITOR_DET', password='password123')

        class EmptyHistQS:
            def order_by(self, *args, **kwargs):
                return []

        with patch('reportes.views.HistRecibos.objects.filter', return_value=EmptyHistQS()):
            resp = self.client.get(self.url_listado)

        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('id="btnVerDetalles"', html)
        self.assertIn('id="vistaFiltrosDetalles"', html)
        self.assertIn('id="detalleFiltroParte"', html)
        self.assertIn('id="detalleFiltroMes"', html)
        self.assertIn('id="detalleFiltroAnio"', html)
        self.assertIn('id="btnExportarDetallesExcel"', html)
        self.assertIn('id="tablaDetallesCaracteristicas"', html)
        self.assertIn('<th>proveedor</th>', html)

    def test_detalles_requiere_login_y_permiso(self):
        resp_anon = self.client.get(self.url_detalles)
        self.assertEqual(resp_anon.status_code, 302)

        self.client.login(username='SIN_PERM', password='password123')
        resp_sin = self.client.get(self.url_detalles)
        self.assertEqual(resp_sin.status_code, 302)

    def test_persistir_detalles_guarda_proveedor(self):
        reg = RegistroInspeccion.objects.create(
            fecha='2026-11-13',
            hora_inspeccion='08:00:00',
            lote='LOTE-PROV-01',
            num_parte='PARTE-PROV-01',
            proveedor='PROVEEDOR DELTA SRL',
            estado='ACEPTADO',
            inspector='AUDITOR_DET'
        )
        with patch('listado_inspeccion.views_inspeccion.tblrec_caracteristicas.objects.filter', return_value=[]):
            _persistir_detalles_inspeccion(
                reg,
                [{
                    'pieza_num': 1,
                    'categoria': 'VISUAL',
                    'especificacion': 'SIN OXIDO',
                    'metodo': 'VISUAL',
                    'resultado': 'aceptada',
                }],
                'PARTE-PROV-01'
            )
        det = DetalleInspeccion.objects.filter(id_registro=reg.id_registro).first()
        self.assertIsNotNone(det)
        self.assertEqual(det.proveedor, 'PROVEEDOR DELTA SRL')
        self.assertEqual(det.num_parte, 'PARTE-PROV-01')
        self.assertEqual(det.estado, 'BUENO')

    def test_exportar_detalles_excel_respeta_filtros_y_columnas(self):
        from io import BytesIO
        import openpyxl

        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(
            self.url_exportar_detalles,
            {'num_parte': 'S257566360000', 'mes': '1', 'anio': '2025'}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        self.assertIn('Reporte_Caracteristicas_S257566360000_', resp['Content-Disposition'])

        wb = openpyxl.load_workbook(BytesIO(resp.content))
        ws = wb.active
        headers = [ws.cell(row=4, column=c).value for c in range(1, 17)]
        self.assertEqual(headers, [
            'id_inspeccion', 'id_registro', 'lote', 'num_parte', 'proveedor',
            'componente', 'caracteristica', 'lectura', 'intervaloini',
            'intervalofin', 'met_inspeccion', 'estado', 'fecha_registro',
            'inspector', 'estado_registro', 'descripcion'
        ])
        self.assertEqual(ws.max_row, 5)
        self.assertEqual(ws.cell(row=5, column=4).value, 'S257566360000')
        self.assertEqual(ws.cell(row=5, column=5).value, 'PROVEEDOR ALPHA SA')
        self.assertEqual(ws.cell(row=5, column=8).value, 6.02)

    def test_exportar_detalles_excel_requiere_login_y_permiso(self):
        resp_anon = self.client.get(self.url_exportar_detalles)
        self.assertEqual(resp_anon.status_code, 302)

        self.client.login(username='SIN_PERM', password='password123')
        resp_sin = self.client.get(self.url_exportar_detalles)
        self.assertEqual(resp_sin.status_code, 302)

    def test_filtrar_por_num_parte_mes_y_anio(self):
        self.client.login(username='AUDITOR_DET', password='password123')

        # Todas las características del número de parte S257566360000
        resp_all = self.client.get(self.url_detalles, {'num_parte': 'S257566360000'})
        self.assertEqual(resp_all.status_code, 200)
        data_all = resp_all.json()
        self.assertEqual(data_all['status'], 'success')
        self.assertEqual(data_all['total'], 2)
        proveedores = [d['proveedor'] for d in data_all['detalles']]
        self.assertIn('PROVEEDOR ALPHA SA', proveedores)
        self.assertIn('PROVEEDOR BETA SA', proveedores)

        # Filtro por mes=1 y anio=2025
        resp_ene = self.client.get(
            self.url_detalles,
            {'num_parte': 'S257566360000', 'mes': '1', 'anio': '2025'}
        )
        self.assertEqual(resp_ene.status_code, 200)
        data_ene = resp_ene.json()
        self.assertEqual(data_ene['total'], 1)
        self.assertEqual(data_ene['detalles'][0]['id_inspeccion'], self.det_ene.id_inspeccion)
        self.assertEqual(data_ene['detalles'][0]['proveedor'], 'PROVEEDOR ALPHA SA')
        self.assertEqual(data_ene['detalles'][0]['lectura'], 6.02)

        # Filtro por mes=11 y anio=2026
        resp_nov = self.client.get(
            self.url_detalles,
            {'num_parte': 'S257566360000', 'mes': '11', 'anio': '2026'}
        )
        self.assertEqual(resp_nov.status_code, 200)
        data_nov = resp_nov.json()
        self.assertEqual(data_nov['total'], 1)
        self.assertEqual(data_nov['detalles'][0]['id_inspeccion'], self.det_nov.id_inspeccion)
        self.assertEqual(data_nov['detalles'][0]['proveedor'], 'PROVEEDOR BETA SA')

    def test_validacion_mes_y_anio_invalidos(self):
        self.client.login(username='AUDITOR_DET', password='password123')

        resp_mes = self.client.get(self.url_detalles, {'mes': '13'})
        self.assertEqual(resp_mes.status_code, 400)

        resp_anio = self.client.get(self.url_detalles, {'anio': '26'})
        self.assertEqual(resp_anio.status_code, 400)


class FormatoFir001ExcelYCorreoTests(TestCase):
    def setUp(self):
        import django
        from django.test import override_settings
        email_override = (
            {'MAILERS': {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}}
            if django.VERSION >= (6, 0)
            else {'EMAIL_BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}
        )
        self._override = override_settings(**email_override)
        self._override.enable()
        self.addCleanup(self._override.disable)

        asegurar_roles_y_permisos()
        self.client = Client()

        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        self.usuario_con_correo = User.objects.create_user(
            username='AUDITOR_EMAIL',
            password='password123',
            email='auditor.calidad@nidec.com',
        )
        self.usuario_con_correo.groups.add(self.grupo_auditor)

        self.usuario_sin_correo = User.objects.create_user(
            username='AUDITOR_SIN_EMAIL',
            password='password123',
            email='',
        )
        self.usuario_sin_correo.groups.add(self.grupo_auditor)

        self.usuario_correo_invalido = User.objects.create_user(
            username='AUDITOR_BAD_EMAIL',
            password='password123',
            email='correo-invalido',
        )
        self.usuario_correo_invalido.groups.add(self.grupo_auditor)

        self.registro = RegistroInspeccion.objects.create(
            fecha='2026-10-23',
            hora_inspeccion='10:15:00',
            lote='1022261',
            num_parte='X277755120005',
            componente='ROTOR',
            proveedor='CIM IO PLANT CMD',
            cantidad_lote='199',
            muestra_medible=10,
            num_desviacion=301,
            num_scar=402,
            num_or=15474,
            descripcion='52+/-1 (49.74) STACK MENOR',
            estado='RECHAZADO',
            inspector='Tobias PC.',
        )

        self.url_listado = reverse('reportes:listado')
        self.url_generar_excel = reverse('reportes:generar_excel_fir001')
        self.url_enviar_correo = reverse('reportes:enviar_correo_fir001')

        self.payload_fir001 = {
            'id_registro': self.registro.id_registro,
            'num_parte': 'X277755120005',
            'descripcion': 'ROTOR',
            'fecha': 'OCTUBRE 23, 2026',
            'inspector': 'Tobias PC.',
            'cantidad': '199',
            'proveedor': 'CIM IO PLANT CMD',
            'lote': '1022261',
            'defecto': '52±1 (49.74) STACK MENOR',
            'muestra_aql': '10',
            'rechazos': '1',
            'descripcion_retrabajo': 'Sorteo al 100% e identificación',
            'sir': '402',
            'rr': 'RR-08',
            'dev': '301',
            'buenas': '195',
            'retrabajadas': '3',
            'malas': '1',
            'horas_personas': '2',
            'horas_duracion': '1.5',
            'fecha_retrabajo': '24/10/2026',
            'responsable': 'Juan Pérez',
            'folio': '15474',
        }

    @patch('reportes.views.enriquecer_registros_con_histrecibos')
    def test_listado_muestra_boton_y_control_correo_segun_usuario(self, _mock_enriquecer):
        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp_ok = self.client.get(self.url_listado)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertTrue(resp_ok.context['usuario_tiene_email'])
        html_ok = resp_ok.content.decode('utf-8')
        self.assertIn('btn-fir001-reporte', html_ok)
        self.assertIn('usuarioTieneEmail: true', html_ok)
        self.assertIn('auditor.calidad@nidec.com', html_ok)

        self.client.login(username='AUDITOR_SIN_EMAIL', password='password123')
        resp_no = self.client.get(self.url_listado)
        self.assertEqual(resp_no.status_code, 200)
        self.assertFalse(resp_no.context['usuario_tiene_email'])
        html_no = resp_no.content.decode('utf-8')
        self.assertIn('btn-fir001-reporte', html_no)
        self.assertIn('usuarioTieneEmail: false', html_no)
        self.assertIn('Opción restringida para su usuario', html_no)

    @patch('reportes.views.enriquecer_registros_con_histrecibos')
    def test_boton_fir001_solo_aparece_en_lotes_rechazados_a_la_izquierda_de_modificar(self, _mock_enriquecer):
        RegistroInspeccion.objects.create(
            fecha='2026-10-24',
            hora_inspeccion='11:00:00',
            lote='LOTE-ACEP-001',
            num_parte='NP-ACEPTADO',
            estado='ACEPTADO',
            inspector='Tobias PC.',
        )
        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp = self.client.get(self.url_listado, {'lote': 'LOTE-ACEP-001'})
        self.assertEqual(resp.status_code, 200)
        html_acep = resp.content.decode('utf-8')
        self.assertIn('class="btn-imprimir-etiqueta-reporte"', html_acep)
        self.assertNotIn('class="btn-fir001-reporte"', html_acep)

        resp_rech = self.client.get(self.url_listado, {'lote': '1022261'})
        self.assertEqual(resp_rech.status_code, 200)
        html_rech = resp_rech.content.decode('utf-8')
        self.assertIn('class="btn-fir001-reporte"', html_rech)
        self.assertNotIn('class="btn-imprimir-etiqueta-reporte"', html_rech)

    def test_generar_excel_fir001_replica_primera_hoja(self):
        from io import BytesIO
        import openpyxl

        # Incluso un usuario sin correo puede llenar el modal y descargar el Excel
        self.client.login(username='AUDITOR_SIN_EMAIL', password='password123')
        resp = self.client.post(self.url_generar_excel, self.payload_fir001)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertIn('FIR-001_Folio-15474_Lote-1022261_', resp['Content-Disposition'])

        wb = openpyxl.load_workbook(BytesIO(resp.content))
        ws = wb.active
        self.assertEqual(ws['C3'].value, 'RECHAZADO NO USAR')
        self.assertEqual(ws['K3'].value, 'RECHAZADO NO USAR')
        self.assertEqual(ws['C5'].value, 'X277755120005')
        self.assertEqual(ws['K5'].value, 'X277755120005')
        self.assertEqual(ws['E5'].value, 'ROTOR')
        self.assertEqual(ws['C7'].value, 'OCTUBRE 23, 2026')
        self.assertEqual(ws['E7'].value, 'Tobias PC.')
        self.assertEqual(ws['D8'].value, '199')
        self.assertEqual(ws['D9'].value, '1022261')
        self.assertEqual(ws['E9'].value, 'CIM IO PLANT CMD')
        self.assertEqual(ws['C11'].value, '52±1 (49.74) STACK MENOR')
        self.assertEqual(ws['D13'].value, '10')
        self.assertEqual(ws['F13'].value, '1')
        self.assertEqual(ws['C16'].value, 'Sorteo al 100% e identificación')
        self.assertIn('402', ws['C18'].value)
        self.assertIn('RR-08', ws['C18'].value)
        self.assertIn('301', ws['C18'].value)
        self.assertEqual(ws['C22'].value, 'BUENAS: 195')
        self.assertEqual(ws['C23'].value, 'RETRABAJADAS: 3')
        self.assertEqual(ws['C24'].value, 'MALAS: 1')
        self.assertEqual(ws['C26'].value, 'HORAS HOMBRE: 2 (per) x 1.5 (hrs) = 3')
        self.assertEqual(ws['C28'].value, 'FECHA: 24/10/2026')
        self.assertEqual(ws['C30'].value, 'FIRMA DEL RESPONSABLE: Juan Pérez')
        self.assertEqual(ws['D32'].value, 15474)
        self.assertEqual(ws['L32'].value, 15474)
        self.assertEqual(ws['F32'].value, 'FIR-001')
        self.assertEqual(ws['N32'].value, 'FIR-001')

    def test_usuario_sin_correo_o_invalido_no_puede_enviar_correo(self):
        from django.core import mail

        for username in ('AUDITOR_SIN_EMAIL', 'AUDITOR_BAD_EMAIL'):
            self.client.login(username=username, password='password123')
            resp = self.client.post(
                self.url_enviar_correo,
                {**self.payload_fir001, 'destinatarios': 'ingenieria@nidec.com'},
            )
            self.assertEqual(resp.status_code, 403)
            self.assertEqual(resp.json().get('status'), 'error')
        self.assertEqual(len(mail.outbox), 0)

    def test_validacion_destinatarios_correo_departamentos(self):
        from django.core import mail

        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp_vacio = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': ''},
        )
        self.assertEqual(resp_vacio.status_code, 400)

        resp_bad = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': 'calidad@nidec.com, no_es_correo'},
        )
        self.assertEqual(resp_bad.status_code, 400)
        self.assertIn('no_es_correo', resp_bad.json().get('message', ''))
        self.assertEqual(len(mail.outbox), 0)

    def test_usuario_con_correo_valido_envia_correo_con_adjunto_excel(self):
        from io import BytesIO
        import openpyxl
        from django.core import mail

        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp = self.client.post(
            self.url_enviar_correo,
            {
                **self.payload_fir001,
                'destinatarios': '["ingenieria@nidec.com", "produccion@nidec.com"]',
                'mensaje_correo': 'Favor de revisar lote detenido en línea 3.',
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.assertEqual(data.get('destinatarios'), ['ingenieria@nidec.com', 'produccion@nidec.com'])

        self.assertEqual(len(mail.outbox), 1)
        enviado = mail.outbox[0]
        self.assertEqual(enviado.to, ['ingenieria@nidec.com', 'produccion@nidec.com'])
        self.assertEqual(enviado.reply_to, ['auditor.calidad@nidec.com'])
        self.assertIn('X277755120005', enviado.subject)
        self.assertIn('15474', enviado.subject)
        self.assertIn('Favor de revisar lote detenido en línea 3.', enviado.body)
        self.assertEqual(len(enviado.attachments), 1)

        adj_nombre, adj_bytes, adj_mime = enviado.attachments[0]
        self.assertTrue(adj_nombre.endswith('.xlsx'))
        self.assertEqual(adj_mime, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        wb = openpyxl.load_workbook(BytesIO(adj_bytes))
        self.assertEqual(wb.active['C3'].value, 'RECHAZADO NO USAR')
        self.assertEqual(wb.active['D32'].value, 15474)

