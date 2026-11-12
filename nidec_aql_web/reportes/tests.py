from datetime import datetime
from unittest.mock import patch
from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.urls import reverse
from django.utils import timezone
from reportes.models import RegistroInspeccion, DetalleInspeccion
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


class DetallesInspeccionReportesTest(TestCase):
    def setUp(self):
        asegurar_roles_y_permisos()
        self.client = Client()
        self.grupo_auditor, _ = Group.objects.get_or_create(name='Auditor')
        self.auditor = User.objects.create_user(username='AUDITOR_DET', password='password123')
        self.auditor.groups.add(self.grupo_auditor)

        self.registro = RegistroInspeccion.objects.create(
            fecha='2026-11-12',
            hora_inspeccion='10:15:00',
            lote='1361',
            num_parte='S257566360000',
            proveedor='PROV-A',
            estado='ACEPTADO',
            inspector='emdpet01'
        )
        self.detalle_medible = DetalleInspeccion.objects.create(
            id_registro=self.registro.id_registro,
            lote='1361',
            num_parte='S257566360000',
            componente=1,
            caracteristica='6.035 + 0.015 - 0.015',
            lectura=6.02,
            intervaloini=6.02,
            intervalofin=6.05,
            met_inspeccion='VERNIER ALTURA',
            estado='Aceptado',
            fecha_registro=timezone.make_aware(datetime(2010, 1, 4, 11, 59)),
            inspector='emdpet01',
            estado_registro='ACEPTADO',
            descripcion=None,
        )
        self.detalle_visual = DetalleInspeccion.objects.create(
            id_registro=self.registro.id_registro,
            lote='1361',
            num_parte='S257566360000',
            componente=0,
            caracteristica='+0.508-0.51',
            lectura=None,
            intervaloini=None,
            intervalofin=None,
            met_inspeccion='GO / NO GO',
            estado='BUENO',
            fecha_registro=timezone.make_aware(datetime(2010, 1, 4, 12, 4)),
            inspector='emdpet01',
            estado_registro='ACEPTADO',
            descripcion=None,
        )
        self.url_detalles = reverse('reportes:detalles_inspeccion')

    def test_obtener_detalles_parametro_invalido(self):
        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(self.url_detalles, {'id_registro': 'abc'})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json().get('status'), 'error')

    def test_obtener_detalles_no_existente(self):
        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(self.url_detalles, {'id_registro': 999999})
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json().get('status'), 'error')

    def test_obtener_detalles_registro_valido(self):
        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(self.url_detalles, {'id_registro': self.registro.id_registro})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.assertEqual(data.get('total'), 2)
        detalles = data.get('detalles', [])
        self.assertEqual(len(detalles), 2)
        self.assertEqual(detalles[0]['id_inspeccion'], self.detalle_medible.id_inspeccion)
        self.assertEqual(detalles[0]['caracteristica'], '6.035 + 0.015 - 0.015')
        self.assertAlmostEqual(detalles[0]['lectura'], 6.02)
        self.assertAlmostEqual(detalles[0]['intervaloini'], 6.02)
        self.assertAlmostEqual(detalles[0]['intervalofin'], 6.05)
        self.assertEqual(detalles[0]['met_inspeccion'], 'VERNIER ALTURA')
        self.assertEqual(detalles[0]['estado'], 'Aceptado')
        self.assertEqual(detalles[0]['estado_registro'], 'ACEPTADO')
        self.assertIsNone(detalles[1]['lectura'])
        self.assertEqual(detalles[1]['estado'], 'BUENO')

    def test_obtener_detalles_registro_sin_caracteristicas(self):
        registro_vacio = RegistroInspeccion.objects.create(
            fecha='2026-11-12',
            hora_inspeccion='11:00:00',
            lote='LOTE-VACIO',
            num_parte='NP-VACIO',
            proveedor='PROV-B',
            estado='ACEPTADO',
            inspector='AUDITOR_DET'
        )
        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(self.url_detalles, {'id_registro': registro_vacio.id_registro})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'success')
        self.assertEqual(data.get('total'), 0)
        self.assertEqual(data.get('detalles'), [])

    @patch('reportes.views.enriquecer_registros_con_histrecibos')
    def test_vista_listado_contiene_ui_ver_detalles(self, _mock_enriquecer):
        self.client.login(username='AUDITOR_DET', password='password123')
        resp = self.client.get(reverse('reportes:listado'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'fila-reporte')
        self.assertContains(resp, 'barraSeleccionDetalles')
        self.assertContains(resp, 'btnVerDetallesRegistro')
        self.assertContains(resp, 'seccionDetallesInspeccion')
        self.assertContains(resp, 'tablaDetallesInspeccion')
        self.assertContains(resp, self.url_detalles)
