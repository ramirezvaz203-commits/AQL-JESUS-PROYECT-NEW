from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.urls import reverse
from reportes.models import RegistroInspeccion, DetalleInspeccion, ConsecutivoRechazo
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
        # 2026-11-12 14:30 UTC corresponde a 2026-11-12 08:30 en America/Monterrey (-06:00)
        self.assertEqual(data_nov['detalles'][0]['fecha_registro'], '2026-11-12 08:30')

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
            email='auditor.calidad@nidec-motor.com',
        )
        self.usuario_con_correo.groups.add(self.grupo_auditor)

        self.usuario_ga = User.objects.create_user(
            username='AUDITOR_GA',
            password='password123',
            email='auditor.ga@nidec-ga.com',
        )
        self.usuario_ga.groups.add(self.grupo_auditor)

        self.usuario_personal_gmail = User.objects.create_user(
            username='AUDITOR_GMAIL',
            password='password123',
            email='personal@gmail.com',
        )
        self.usuario_personal_gmail.groups.add(self.grupo_auditor)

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
            'folio': '',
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
        self.assertIn('auditor.calidad@nidec-motor.com', html_ok)
        self.assertIn('id="btnAbrirInputCorreo"', html_ok)
        self.assertNotIn('id="firProveedorCorreo"', html_ok)
        self.assertIn('id="firCorreoInputRow"', html_ok)
        self.assertNotIn('id="firMensajeCorreo"', html_ok)
        self.assertNotIn('id="firDescripcionRetrabajo"', html_ok)
        self.assertNotIn('id="firSir"', html_ok)
        self.assertNotIn('id="firRr"', html_ok)
        self.assertIn('id="firDev"', html_ok)
        self.assertIn('DESVIACIÓN (DEV#):', html_ok)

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
        self.assertIn('filename="FIR-001 Rechazado 15475.xlsx"', resp['Content-Disposition'])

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
        self.assertNotIn('SIR', ws['C18'].value)
        self.assertNotIn('R&R', ws['C18'].value)
        self.assertEqual(ws['C18'].value, 'DEV#: 301')
        self.assertEqual(ws['K18'].value, 'DEV#: 301')
        self.assertEqual(ws['C22'].value, 'BUENAS: 195')
        self.assertEqual(ws['C23'].value, 'RETRABAJADAS: 3')
        self.assertEqual(ws['C24'].value, 'MALAS: 1')
        self.assertEqual(ws['C26'].value, 'HORAS HOMBRE: 2 (per) x 1.5 (hrs) = 3')
        self.assertEqual(ws['C28'].value, 'FECHA: 24/10/2026')
        self.assertEqual(ws['C30'].value, 'FIRMA DEL RESPONSABLE: Juan Pérez')
        self.assertEqual(ws['D32'].value, 15475)
        self.assertEqual(ws['L32'].value, 15475)
        self.assertEqual(resp['X-FIR001-Folio'], '15475')
        self.assertEqual(ws['F32'].value, 'FIR-001')
        self.assertEqual(ws['N32'].value, 'FIR-001')

        reg_cons = ConsecutivoRechazo.objects.get(consecutivo=15475)
        self.assertEqual(reg_cons.numero_parte, 'X277755120005')
        self.assertEqual(reg_cons.descripcion, 'ROTOR')
        self.assertEqual(reg_cons.cantidad, '199')
        self.assertEqual(reg_cons.lote, '1022261')
        self.assertEqual(reg_cons.proveedor, 'CIM IO PLANT CMD')
        self.assertEqual(reg_cons.fecha_rechazo, 'OCTUBRE 23, 2026')
        self.assertEqual(reg_cons.defecto, '52±1 (49.74) STACK MENOR')
        self.assertEqual(reg_cons.responsable, 'Juan Pérez')

    def test_usuario_sin_correo_o_invalido_no_puede_enviar_correo(self):
        for username in ('AUDITOR_SIN_EMAIL', 'AUDITOR_BAD_EMAIL', 'AUDITOR_GMAIL'):
            self.client.login(username=username, password='password123')
            resp = self.client.post(
                self.url_enviar_correo,
                {**self.payload_fir001, 'destinatarios': 'ingenieria@nidec-motor.com'},
            )
            self.assertEqual(resp.status_code, 403)
            self.assertEqual(resp.json().get('status'), 'error')

    def test_validacion_destinatarios_correo_departamentos(self):
        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp_vacio = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': ''},
        )
        self.assertEqual(resp_vacio.status_code, 400)

        resp_bad = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': 'calidad@nidec-motor.com, no_es_correo'},
        )
        self.assertEqual(resp_bad.status_code, 400)
        self.assertIn('no_es_correo', resp_bad.json().get('message', ''))

        resp_dominio = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': 'calidad@nidec-motor.com, externo@gmail.com'},
        )
        self.assertEqual(resp_dominio.status_code, 400)
        self.assertIn('externo@gmail.com', resp_dominio.json().get('message', ''))

    def test_usuario_con_correo_valido_abre_mailto_sin_descargar_excel(self):
        self.client.login(username='AUDITOR_EMAIL', password='password123')
        resp = self.client.post(
            self.url_enviar_correo,
            {
                **self.payload_fir001,
                'destinatarios': '["ingenieria@nidec-motor.com", "produccion@nidec-ga.com"]',
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.assertEqual(data.get('destinatarios'), ['ingenieria@nidec-motor.com', 'produccion@nidec-ga.com'])
        self.assertNotIn('excel_base64', data)
        self.assertIn('X277755120005', data.get('asunto', ''))
        self.assertIn('15475', data.get('asunto', ''))
        self.assertEqual(data.get('folio'), '15475')

        self.assertEqual(data.get('proveedor'), 'outlook')
        self.assertTrue(data.get('url_redaccion', '').startswith('https://outlook.office.com/mail/deeplink/compose?'))

        urls_correo = data.get('urls_correo', {})
        self.assertTrue(urls_correo.get('gmail', '').startswith('https://mail.google.com/mail/?'))
        self.assertIn('authuser=auditor.calidad%40nidec-motor.com', urls_correo.get('gmail', ''))
        self.assertTrue(urls_correo.get('outlook', '').startswith('https://outlook.office.com/mail/deeplink/compose?'))
        self.assertTrue(urls_correo.get('mailto', '').startswith('mailto:ingenieria@nidec-motor.com,produccion@nidec-ga.com?'))
        self.assertTrue(urls_correo.get('mailto', '').endswith('body='))
        self.assertNotIn('+', urls_correo.get('gmail', ''))
        self.assertNotIn('+', urls_correo.get('outlook', ''))
        self.assertNotIn('+', urls_correo.get('mailto', ''))
        self.assertLessEqual(len(urls_correo.get('mailto', '')), 1900)

        # Verificar también usuario con dominio @nidec-ga.com -> abre Gmail automáticamente
        self.client.login(username='AUDITOR_GA', password='password123')
        resp_ga = self.client.post(
            self.url_enviar_correo,
            {**self.payload_fir001, 'destinatarios': 'calidad@nidec-ga.com'},
        )
        self.assertEqual(resp_ga.status_code, 200)
        data_ga = resp_ga.json()
        self.assertEqual(data_ga.get('proveedor'), 'gmail')
        self.assertTrue(data_ga.get('url_redaccion', '').startswith('https://mail.google.com/mail/?'))
        self.assertIn('authuser=auditor.ga%40nidec-ga.com', data_ga.get('url_redaccion', ''))

    def test_folio_consecutivo_fir001_desde_15475(self):
        self.client.login(username='AUDITOR_EMAIL', password='password123')
        url_folio = reverse('reportes:obtener_folio_fir001')

        # Previsualización antes de generar: debe sugerir 15475 (base 15474 + 1)
        resp_prev = self.client.get(url_folio, {'id_registro': self.registro.id_registro})
        self.assertEqual(resp_prev.status_code, 200)
        self.assertEqual(resp_prev.json()['folio'], 15475)
        self.assertFalse(resp_prev.json()['asignado'])

        # Al generar Excel para el primer rechazo, guarda en ConsecutivoRechazo y asigna 15475
        resp_ex1 = self.client.post(self.url_generar_excel, self.payload_fir001)
        self.assertEqual(resp_ex1.status_code, 200)
        self.assertEqual(resp_ex1['X-FIR001-Folio'], '15475')
        self.assertIn('filename="FIR-001 Rechazado 15475.xlsx"', resp_ex1['Content-Disposition'])
        self.assertTrue(ConsecutivoRechazo.objects.filter(consecutivo=15475).exists())

        # Al abrir el modal nuevamente para el MISMO lote debe sugerir el consecutivo siguiente (15476)
        resp_mismo = self.client.get(url_folio, {'id_registro': self.registro.id_registro})
        self.assertEqual(resp_mismo.json()['folio'], 15476)
        self.assertFalse(resp_mismo.json()['asignado'])

        # No permite repetir un folio ya existente en tblrec_consecutivo_rechazos
        resp_dup = self.client.post(
            self.url_generar_excel,
            {**self.payload_fir001, 'folio': '15475', 'defecto': 'INTENTO DUPLICADO'},
        )
        self.assertEqual(resp_dup.status_code, 409)
        self.assertEqual(resp_dup.json().get('code'), 'FOLIO_DUPLICADO')
        self.assertEqual(resp_dup.json().get('siguiente_disponible'), 15476)
        self.assertEqual(
            ConsecutivoRechazo.objects.get(consecutivo=15475).defecto,
            '52±1 (49.74) STACK MENOR',
        )

        # Para el mismo lote el usuario puede indicar manualmente otro folio disponible (ej. 15480)
        resp_custom = self.client.post(
            self.url_generar_excel,
            {**self.payload_fir001, 'folio': '15480', 'responsable': ''},
        )
        self.assertEqual(resp_custom.status_code, 200)
        self.assertEqual(resp_custom['X-FIR001-Folio'], '15480')
        self.assertIn('filename="FIR-001 Rechazado 15480.xlsx"', resp_custom['Content-Disposition'])
        self.assertEqual(ConsecutivoRechazo.objects.get(consecutivo=15480).responsable, 'Tobias PC.')

        # El siguiente FIR (otro registro) sugiere automáticamente MAX(consecutivo) + 1 = 15481
        reg2 = RegistroInspeccion.objects.create(
            fecha='2026-10-25',
            hora_inspeccion='12:00:00',
            lote='1022262',
            num_parte='X277755120006',
            estado='RECHAZADO',
            inspector='Tobias PC.',
        )
        resp_prev2 = self.client.get(url_folio, {'id_registro': reg2.id_registro})
        self.assertEqual(resp_prev2.json()['folio'], 15481)
        self.assertFalse(resp_prev2.json()['asignado'])

        resp_ex2 = self.client.post(
            self.url_generar_excel,
            {**self.payload_fir001, 'id_registro': reg2.id_registro, 'folio': '15481'},
        )
        self.assertEqual(resp_ex2.status_code, 200)
        self.assertEqual(resp_ex2['X-FIR001-Folio'], '15481')
        self.assertIn('filename="FIR-001 Rechazado 15481.xlsx"', resp_ex2['Content-Disposition'])
        self.assertTrue(ConsecutivoRechazo.objects.filter(consecutivo=15481).exists())


class ColumnaNombreAuditorReportesTest(TestCase):
    def setUp(self):
        asegurar_roles_y_permisos()
        self.client = Client()
        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')

        self.auditor = User.objects.create_user(
            username='NMC999',
            password='password123',
            first_name='Juan Carlos',
            last_name='Pérez López',
        )
        self.auditor.groups.add(self.grupo_auditor)

        self.registro = RegistroInspeccion.objects.create(
            fecha='2026-11-18',
            hora_inspeccion='10:30:00',
            lote='LOTE-NOM-001',
            num_parte='NP-NOM-100',
            proveedor='PROV-NOM',
            estado='ACEPTADO',
            inspector='NMC999',
        )
        self.registro_sin_usuario = RegistroInspeccion.objects.create(
            fecha='2026-11-18',
            hora_inspeccion='11:00:00',
            lote='LOTE-NOM-002',
            num_parte='NP-NOM-200',
            proveedor='PROV-NOM',
            estado='RECHAZADO',
            inspector='LEGACY_USER',
        )

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_listado_muestra_columna_nombre_primer_nombre_y_apellido(self, _mock_hist):
        self.client.login(username='NMC999', password='password123')
        resp = self.client.get(reverse('reportes:listado'))
        self.assertEqual(resp.status_code, 200)
        contenido = resp.content.decode('utf-8')
        self.assertIn('>NOMBRE</th>', contenido)
        self.assertIn('<td>Juan Pérez</td>', contenido)
        self.assertNotIn('Juan Carlos Pérez López', contenido)

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_exportar_excel_incluye_columna_nombre_y_estado(self, _mock_hist):
        import io
        import openpyxl

        self.client.login(username='NMC999', password='password123')
        resp = self.client.get(reverse('reportes:exportar_excel'))
        self.assertEqual(resp.status_code, 200)

        wb = openpyxl.load_workbook(io.BytesIO(resp.content))
        ws = wb.active
        headers = [ws.cell(row=4, column=c).value for c in range(1, 26)]
        self.assertEqual(headers[9], 'AUDITOR / INSPECTOR')
        self.assertEqual(headers[10], 'NOMBRE')
        self.assertEqual(headers[11], 'ESTADO')

        filas = {
            ws.cell(row=r, column=4).value: {
                'inspector': ws.cell(row=r, column=10).value,
                'nombre': ws.cell(row=r, column=11).value,
                'estado': ws.cell(row=r, column=12).value,
            }
            for r in range(5, ws.max_row + 1)
        }
        self.assertEqual(filas['LOTE-NOM-001']['inspector'], 'NMC999')
        self.assertEqual(filas['LOTE-NOM-001']['nombre'], 'Juan Pérez')
        self.assertEqual(filas['LOTE-NOM-001']['estado'], 'ACEPTADO')
        self.assertEqual(filas['LOTE-NOM-002']['nombre'], '---')
        self.assertEqual(filas['LOTE-NOM-002']['estado'], 'RECHAZADO')

    def test_calcular_horas_hombre_backend_ajax(self):
        grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        user = User.objects.create_user(username='AUDITOR_HH', password='password123')
        user.groups.add(grupo_auditor)
        self.client.login(username='AUDITOR_HH', password='password123')

        url_hh = reverse('reportes:calcular_horas_hombre_fir001')

        resp_dec = self.client.post(url_hh, {'horas_personas': '2', 'horas_duracion': '1.5'})
        self.assertEqual(resp_dec.status_code, 200)
        self.assertEqual(resp_dec.json()['horas_total'], '3')

        resp_coma = self.client.post(url_hh, {'horas_personas': '3', 'horas_duracion': '1,25'})
        self.assertEqual(resp_coma.status_code, 200)
        self.assertEqual(resp_coma.json()['horas_total'], '3.75')

        resp_vacio = self.client.post(url_hh, {'horas_personas': '2', 'horas_duracion': ''})
        self.assertEqual(resp_vacio.status_code, 200)
        self.assertEqual(resp_vacio.json()['horas_total'], '')

        resp_neg = self.client.post(url_hh, {'horas_personas': '-1', 'horas_duracion': '4'})
        self.assertEqual(resp_neg.status_code, 200)
        self.assertEqual(resp_neg.json()['horas_total'], '')

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_boton_fir001_precarga_nombre_auditor_y_conteo_rechazos(self, _mock_hist):
        grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        user = User.objects.create_user(
            username='ADM_TEST',
            password='password123',
            first_name='Administrador Calidad',
            last_name='01 Torres',
        )
        user.groups.add(grupo_auditor)

        reg_con_detalles = RegistroInspeccion.objects.create(
            fecha='2026-11-19',
            hora_inspeccion='08:30:00',
            lote='LOTE-FIR-CNT1',
            num_parte='NP-FIR-CNT1',
            estado='RECHAZADO',
            inspector='ADM_TEST',
            muestra_medible=3,
        )
        DetalleInspeccion.objects.create(id_registro=reg_con_detalles.id_registro, estado='Aceptado')
        DetalleInspeccion.objects.create(id_registro=reg_con_detalles.id_registro, estado='BUENO')
        DetalleInspeccion.objects.create(id_registro=reg_con_detalles.id_registro, estado='Rechazado')
        DetalleInspeccion.objects.create(id_registro=reg_con_detalles.id_registro, estado='Rechazado')
        DetalleInspeccion.objects.create(id_registro=reg_con_detalles.id_registro, estado='MALO')

        reg_sin_detalles = RegistroInspeccion.objects.create(
            fecha='2026-11-19',
            hora_inspeccion='09:00:00',
            lote='LOTE-FIR-CNT2',
            num_parte='NP-FIR-CNT2',
            estado='RECHAZADO',
            inspector='LEGACY_AUD',
        )

        self.client.login(username='ADM_TEST', password='password123')
        resp1 = self.client.get(reverse('reportes:listado'), {'lote': 'LOTE-FIR-CNT1'})
        self.assertEqual(resp1.status_code, 200)
        html1 = resp1.content.decode('utf-8')
        self.assertIn('data-inspector="Administrador 01"', html1)
        self.assertIn('data-rechazos="3"', html1)
        self.assertIn('listado_registros.js?v=', html1)

        resp2 = self.client.get(reverse('reportes:listado'), {'lote': 'LOTE-FIR-CNT2'})
        self.assertEqual(resp2.status_code, 200)
        html2 = resp2.content.decode('utf-8')
        self.assertIn('data-inspector="LEGACY_AUD"', html2)
        self.assertIn('data-rechazos="0"', html2)

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_boton_pie_modal_y_pagina_consecutivo_rechazos(self, _mock_hist):
        grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        user = User.objects.create_user(username='AUD_CONS', password='password123')
        user.groups.add(grupo_auditor)

        url_consecutivo = reverse('reportes:consecutivo_rechazos')

        # Requiere autenticación
        resp_anon = self.client.get(url_consecutivo)
        self.assertEqual(resp_anon.status_code, 302)

        ConsecutivoRechazo.objects.create(
            consecutivo=15475,
            numero_parte='NP-CONS-01',
            descripcion='ROTOR',
            cantidad='199',
            lote='LOTE-C1',
            proveedor='PROV-A',
            fecha_rechazo='20/11/2026',
            defecto='OXIDO',
            responsable='Juan Pérez',
        )
        ConsecutivoRechazo.objects.create(
            consecutivo=15476,
            numero_parte='NP-CONS-02',
            descripcion='FLECHA',
            cantidad='50',
            lote='LOTE-C2',
            proveedor='PROV-B',
            fecha_rechazo='20/11/2026',
            defecto='FUERA DE TOLERANCIA',
            responsable='Ana López',
        )

        self.client.login(username='AUD_CONS', password='password123')

        # El pie del modal FIR-001 contiene el enlace en nueva pestaña hacia consecutivo_rechazos
        resp_listado = self.client.get(reverse('reportes:listado'))
        self.assertEqual(resp_listado.status_code, 200)
        html_listado = resp_listado.content.decode('utf-8')
        self.assertIn(f'href="{url_consecutivo}"', html_listado)
        self.assertIn('id="btnVerConsecutivoRechazos"', html_listado)
        self.assertIn('target="_blank"', html_listado)

        # La página de consecutivo muestra ambos registros ordenados descendentemente
        resp_cons = self.client.get(url_consecutivo)
        self.assertEqual(resp_cons.status_code, 200)
        html_cons = resp_cons.content.decode('utf-8')
        self.assertIn('id="tablaConsecutivoRechazos"', html_cons)
        self.assertIn('Consecutivo de Rechazos', html_cons)
        self.assertIn('#15476', html_cons)
        self.assertIn('#15475', html_cons)
        self.assertIn('FUERA DE TOLERANCIA', html_cons)
        self.assertLess(html_cons.index('#15476'), html_cons.index('#15475'))

        # Filtro por folio específico
        resp_folio = self.client.get(url_consecutivo, {'folio': '15475'})
        self.assertEqual(resp_folio.status_code, 200)
        html_folio = resp_folio.content.decode('utf-8')
        self.assertIn('NP-CONS-01', html_folio)
        self.assertNotIn('NP-CONS-02', html_folio)

        # Filtro por búsqueda general
        resp_q = self.client.get(url_consecutivo, {'q': 'Ana López'})
        self.assertEqual(resp_q.status_code, 200)
        html_q = resp_q.content.decode('utf-8')
        self.assertIn('NP-CONS-02', html_q)
        self.assertNotIn('NP-CONS-01', html_q)

        # Botón Exportar a Excel presente en la página conservando filtros activos
        url_export = reverse('reportes:exportar_consecutivo_rechazos_excel')
        self.assertIn('id="btnExportarConsecutivoExcel"', html_q)
        self.assertIn(f'{url_export}?q=Ana+L%C3%B3pez', html_q)

        # Descarga Excel filtrada
        from io import BytesIO
        import openpyxl

        resp_xlsx = self.client.get(url_export, {'q': 'Ana López'})
        self.assertEqual(resp_xlsx.status_code, 200)
        self.assertEqual(
            resp_xlsx['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertIn('Consecutivo_Rechazos_Nidec_', resp_xlsx['Content-Disposition'])

        wb = openpyxl.load_workbook(BytesIO(resp_xlsx.content))
        ws = wb.active
        headers = [ws.cell(row=4, column=c).value for c in range(1, 10)]
        self.assertEqual(headers, [
            'Consecutivo',
            'Número de Parte',
            'Descripción',
            'Cantidad',
            'Lote',
            'Proveedor',
            'Fecha de Rechazo',
            'Defecto',
            'Responsable',
        ])
        self.assertEqual(ws.max_row, 5)
        self.assertEqual(ws.cell(row=5, column=1).value, 15476)
        self.assertEqual(ws.cell(row=5, column=2).value, 'NP-CONS-02')
        self.assertEqual(ws.cell(row=5, column=8).value, 'FUERA DE TOLERANCIA')
        self.assertEqual(ws.cell(row=5, column=9).value, 'Ana López')

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_correos_predeterminados_y_sugerencias_por_sesion(self, _mock_hist):
        import json
        import re

        grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        user_a = User.objects.create_user(
            username='AUD_SES_A',
            password='password123',
            email='auditor.a@nidec-motor.com',
        )
        user_a.groups.add(grupo_auditor)

        user_b = User.objects.create_user(
            username='AUD_SES_B',
            password='password123',
            email='auditor.b@nidec-motor.com',
        )
        user_b.groups.add(grupo_auditor)

        user_sin = User.objects.create_user(
            username='AUD_SES_SIN',
            password='password123',
            email='',
        )
        user_sin.groups.add(grupo_auditor)

        url_guardar = reverse('reportes:guardar_correos_sesion_fir001')
        url_listado = reverse('reportes:listado')

        # Usuario sin correo válido no puede guardar
        self.client.login(username='AUD_SES_SIN', password='password123')
        resp_sin = self.client.post(url_guardar, {'destinatarios': '["calidad@nidec-motor.com"]'})
        self.assertEqual(resp_sin.status_code, 403)

        # Usuario A guarda destinatarios en su sesión
        self.client.login(username='AUD_SES_A', password='password123')
        resp_inv = self.client.post(url_guardar, {'destinatarios': '["externo@gmail.com"]'})
        self.assertEqual(resp_inv.status_code, 400)

        resp_ok = self.client.post(
            url_guardar,
            {'destinatarios': '["calidad@nidec-motor.com", "ingenieria@nidec-ga.com"]'},
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(
            resp_ok.json()['correos'],
            ['calidad@nidec-motor.com', 'ingenieria@nidec-ga.com'],
        )

        # Al recargar el listado en la sesión del Usuario A aparecen precargados por defecto
        resp_list_a = self.client.get(url_listado)
        html_a = resp_list_a.content.decode('utf-8')
        m_pred = re.search(
            r'<script id="fir001CorreosPredeterminadosData" type="application/json">(.*?)</script>',
            html_a,
        )
        m_sug = re.search(
            r'<script id="fir001CorreosSugerenciasData" type="application/json">(.*?)</script>',
            html_a,
        )
        self.assertIsNotNone(m_pred)
        self.assertIsNotNone(m_sug)
        self.assertEqual(
            json.loads(m_pred.group(1)),
            ['calidad@nidec-motor.com', 'ingenieria@nidec-ga.com'],
        )
        self.assertEqual(
            json.loads(m_sug.group(1)),
            ['calidad@nidec-motor.com', 'ingenieria@nidec-ga.com'],
        )

        # Si Usuario A quita uno de los activos, conserva ambos como sugerencias
        resp_upd = self.client.post(
            url_guardar,
            {
                'destinatarios': '["calidad@nidec-motor.com"]',
                'sugerencias': '["calidad@nidec-motor.com", "ingenieria@nidec-ga.com"]',
            },
        )
        self.assertEqual(resp_upd.status_code, 200)
        self.assertEqual(resp_upd.json()['correos'], ['calidad@nidec-motor.com'])
        self.assertEqual(
            resp_upd.json()['sugerencias'],
            ['calidad@nidec-motor.com', 'ingenieria@nidec-ga.com'],
        )

        # La sesión del Usuario B inicia limpia (no hereda correos de Usuario A)
        self.client.login(username='AUD_SES_B', password='password123')
        resp_list_b = self.client.get(url_listado)
        html_b = resp_list_b.content.decode('utf-8')
        m_pred_b = re.search(
            r'<script id="fir001CorreosPredeterminadosData" type="application/json">(.*?)</script>',
            html_b,
        )
        self.assertEqual(json.loads(m_pred_b.group(1)), [])


class FiltroPlantaReportesTest(TestCase):
    def setUp(self):
        asegurar_roles_y_permisos()
        self.client = Client()
        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')

        self.auditor_rey = User.objects.create_user(username='AUD_REY', password='password123')
        self.auditor_rey.groups.add(self.grupo_auditor)
        self.auditor_rey.perfil.planta = 10
        self.auditor_rey.perfil.save()

        self.auditor_mty = User.objects.create_user(username='AUD_MTY', password='password123')
        self.auditor_mty.groups.add(self.grupo_auditor)
        self.auditor_mty.perfil.planta = 20
        self.auditor_mty.perfil.save()

        self.reg_reynosa = RegistroInspeccion.objects.create(
            fecha='2026-11-23',
            hora_inspeccion='08:00:00',
            lote='LOTE-REY-10',
            num_parte='NP-REY-10',
            proveedor='PROV-R',
            estado='ACEPTADO',
            inspector='AUD_REY',
            planta=10,
        )
        self.reg_embraco = RegistroInspeccion.objects.create(
            fecha='2026-11-23',
            hora_inspeccion='08:15:00',
            lote='LOTE-EMB-20',
            num_parte='NP-EMB-20',
            proveedor='PROV-E',
            estado='ACEPTADO',
            inspector='AUD_MTY',
            planta=20,
        )
        self.reg_legacy = RegistroInspeccion.objects.create(
            fecha='2026-11-20',
            hora_inspeccion='09:00:00',
            lote='LOTE-LEG-01',
            num_parte='NP-LEG-01',
            proveedor='PROV-L',
            estado='ACEPTADO',
            inspector='AUD_REY',
            planta=None,
        )

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_filtrar_reportes_por_planta_todas_reynosa_y_embraco(self, _mock_hist):
        self.client.login(username='AUD_MTY', password='password123')
        url = reverse('reportes:listado')

        # 1. Sin filtro (Todas): muestra los 3 registros
        resp_todas = self.client.get(url)
        self.assertEqual(resp_todas.status_code, 200)
        lotes_todas = {r.lote for r in resp_todas.context['registros']}
        self.assertEqual(lotes_todas, {'LOTE-REY-10', 'LOTE-EMB-20', 'LOTE-LEG-01'})

        # 2. Solo Embraco Monterrey (planta=20)
        resp_mty = self.client.get(url, {'planta': '20'})
        self.assertEqual(resp_mty.status_code, 200)
        lotes_mty = {r.lote for r in resp_mty.context['registros']}
        self.assertEqual(lotes_mty, {'LOTE-EMB-20'})

        # 3. Solo Planta Reynosa (planta=10): incluye explícitos 10 e históricos NULL de Reynosa
        resp_rey = self.client.get(url, {'planta': '10'})
        self.assertEqual(resp_rey.status_code, 200)
        lotes_rey = {r.lote for r in resp_rey.context['registros']}
        self.assertEqual(lotes_rey, {'LOTE-REY-10', 'LOTE-LEG-01'})

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_exportar_excel_respeta_filtro_planta_e_incluye_columna_planta(self, _mock_hist):
        import io
        import openpyxl

        self.client.login(username='AUD_MTY', password='password123')
        resp = self.client.get(reverse('reportes:exportar_excel'), {'planta': '20'})
        self.assertEqual(resp.status_code, 200)

        wb = openpyxl.load_workbook(io.BytesIO(resp.content))
        ws = wb.active
        self.assertEqual(ws.cell(row=4, column=26).value, 'PLANTA')
        self.assertEqual(ws.cell(row=4, column=27).value, 'SUB-ID')
        lotes_exportados = [ws.cell(row=r, column=4).value for r in range(5, ws.max_row + 1)]
        self.assertEqual(lotes_exportados, ['LOTE-EMB-20'])
        self.assertEqual(ws.cell(row=5, column=26).value, '20 - Embraco Mty')
        sub_id_exportado = ws.cell(row=5, column=27).value
        self.assertIsInstance(sub_id_exportado, int)
        self.assertGreaterEqual(sub_id_exportado, 100000)
        self.assertLessEqual(sub_id_exportado, 999999)

    @patch('reportes.views.enriquecer_registros_con_histrecibos', side_effect=lambda regs: regs)
    def test_sub_id_aleatorio_seis_digitos_y_filtro(self, _mock_hist):
        for reg in (self.reg_reynosa, self.reg_embraco, self.reg_legacy):
            self.assertIsNotNone(reg.sub_id)
            self.assertGreaterEqual(reg.sub_id, 100000)
            self.assertLessEqual(reg.sub_id, 999999)

        self.client.login(username='AUD_MTY', password='password123')
        resp = self.client.get(reverse('reportes:listado'), {'sub_id': str(self.reg_embraco.sub_id)})
        self.assertEqual(resp.status_code, 200)
        lotes = [r.lote for r in resp.context['registros']]
        self.assertEqual(lotes, ['LOTE-EMB-20'])

