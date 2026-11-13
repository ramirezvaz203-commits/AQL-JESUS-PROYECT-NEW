import json
from datetime import date
from django.contrib.auth.models import Permission, User
from django.db import connection
from django.test import RequestFactory, TestCase
from django.urls import reverse

from adm_numeros.models import herramientas
from herramientas.models import asegurar_esquema_herramientas
from herramientas.views import (
    actualizar_herramienta_ajax,
    agregar_herramienta_ajax,
    eliminar_herramienta_ajax,
    panel_herramientas_view,
)
from main.views import asegurar_roles_y_permisos


class HerramientasPanelTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tbl_herramientas (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    gage_nid VARCHAR(100) NULL,
                    descripcion VARCHAR(150) NOT NULL,
                    estado_cal VARCHAR(50) NULL,
                    ultima_cal DATE NULL,
                    proxima_cal DATE NULL,
                    tipo_cal VARCHAR(50) NULL,
                    condicion VARCHAR(50) NULL,
                    cantidad_disponible INT NOT NULL DEFAULT 1
                );
            """)
        asegurar_esquema_herramientas()

    def setUp(self):
        asegurar_roles_y_permisos()
        self.rf = RequestFactory()
        self.user = User.objects.create_user(username='NMC_TEST', password='Password123*')
        perm = Permission.objects.get(codename='acceso_herramientas')
        self.user.user_permissions.add(perm)

        self.h1 = herramientas.objects.create(
            gage_nid=None,
            descripcion='VERNIER',
            cantidad_disponible=1,
        )
        self.h2 = herramientas.objects.create(
            gage_nid='BA11.06202',
            descripcion='BALL GAGE',
            estado_cal='Aprobado',
            ultima_cal=date(2026, 4, 18),
            proxima_cal=date(2026, 10, 18),
            tipo_cal='Interno',
            condicion='Calibrado',
            cantidad_disponible=1,
        )

    def test_panel_renderiza_todos_los_registros_y_inputs(self):
        req = self.rf.get(reverse('herramientas:panel_herramientas'))
        req.user = self.user
        response = panel_herramientas_view(req)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')
        # Ambos registros deben aparecer (legacy sin gage_nid y registro con gage_nid)
        self.assertIn(f'#{self.h1.id_herramienta}', html)
        self.assertIn('BA11.06202', html)
        self.assertIn(f'id="input-desc-{self.h2.id_herramienta}"', html)
        self.assertIn(f'id="input-estado-cal-{self.h2.id_herramienta}"', html)
        self.assertIn(f'id="input-ultima-cal-{self.h2.id_herramienta}"', html)
        self.assertIn('value="2026-04-18"', html)
        self.assertIn(f'id="input-proxima-cal-{self.h2.id_herramienta}"', html)
        self.assertIn('value="2026-10-18"', html)
        self.assertIn(f'id="input-tipo-cal-{self.h2.id_herramienta}"', html)
        self.assertIn(f'id="input-condicion-{self.h2.id_herramienta}"', html)
        # Gage NID no debe renderizarse como input en la tabla
        self.assertNotIn(f'id="input-gage-nid-{self.h2.id_herramienta}"', html)
        # Las columnas de Cantidad y Estado en Área deben estar eliminadas
        self.assertNotIn('class="th-cantidad"', html)
        self.assertNotIn('class="th-estado"', html)
        self.assertNotIn(f'id="input-cant-{self.h2.id_herramienta}"', html)
        self.assertNotIn(f'id="estado-cell-{self.h2.id_herramienta}"', html)

    def test_busqueda_por_gage_nid(self):
        req = self.rf.get(reverse('herramientas:panel_herramientas'), {'q': 'BA11.06202'})
        req.user = self.user
        response = panel_herramientas_view(req)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')
        self.assertIn('BA11.06202', html)
        self.assertNotIn(f'id="fila-herramienta-{self.h1.id_herramienta}"', html)

    def test_filtros_por_columna_y_paginacion(self):
        # Crear registros extra para verificar paginado (default 25 por página)
        extras = [
            herramientas(
                gage_nid=f'EX.{i:03d}',
                descripcion=f'HERRAMIENTA EXTRA {i}',
                estado_cal='Aprobado',
                ultima_cal=date(2026, 4, 18),
                proxima_cal=date(2026, 10, 18),
                tipo_cal='Externo',
                condicion='Calibrado',
                cantidad_disponible=1,
            )
            for i in range(28)
        ]
        herramientas.objects.bulk_create(extras)

        # Página 1 (25 registros) y página 2 (5 registros)
        req_p1 = self.rf.get(reverse('herramientas:panel_herramientas'))
        req_p1.user = self.user
        resp_p1 = panel_herramientas_view(req_p1)
        self.assertEqual(resp_p1.status_code, 200)
        html_p1 = resp_p1.content.decode('utf-8')
        self.assertEqual(html_p1.count('id="fila-herramienta-'), 25)
        self.assertIn('Página 1 de 2', html_p1)

        req_p2 = self.rf.get(reverse('herramientas:panel_herramientas'), {'page': 2})
        req_p2.user = self.user
        resp_p2 = panel_herramientas_view(req_p2)
        self.assertEqual(resp_p2.status_code, 200)
        html_p2 = resp_p2.content.decode('utf-8')
        self.assertEqual(html_p2.count('id="fila-herramienta-'), 5)
        self.assertIn('Página 2 de 2', html_p2)

        # Filtros por columna: Tipo Cal = Interno, Estado = Aprobado, Descripción = BALL
        req_col = self.rf.get(reverse('herramientas:panel_herramientas'), {
            'f_gage_nid': 'BA11',
            'f_descripcion': 'BALL',
            'f_estado_cal': 'Aprobado',
            'f_ultima_cal': '2026-04-18',
            'f_proxima_cal': '2026-10-18',
            'f_tipo_cal': 'Interno',
            'f_condicion': 'Calibrado',
        })
        req_col.user = self.user
        resp_col = panel_herramientas_view(req_col)
        self.assertEqual(resp_col.status_code, 200)
        html_col = resp_col.content.decode('utf-8')
        self.assertEqual(html_col.count('id="fila-herramienta-'), 1)
        self.assertIn('BA11.06202', html_col)

        # Filtro __VACIO__ para registros sin Gage NID
        req_vacio = self.rf.get(reverse('herramientas:panel_herramientas'), {'f_gage_nid': '__VACIO__'})
        req_vacio.user = self.user
        resp_vacio = panel_herramientas_view(req_vacio)
        html_vacio = resp_vacio.content.decode('utf-8')
        self.assertEqual(html_vacio.count('id="fila-herramienta-'), 1)
        self.assertIn(f'id="fila-herramienta-{self.h1.id_herramienta}"', html_vacio)

    def test_actualizar_campos_en_linea_y_permitir_descripcion_repetida(self):
        req = self.rf.post(
            reverse('herramientas:actualizar_herramienta_ajax'),
            data=json.dumps({
                'id_herramienta': self.h1.id_herramienta,
                'descripcion': 'BALL GAGE',
                'estado_cal': 'Pendiente',
                'ultima_cal': '2026-05-01',
                'proxima_cal': '2026-11-01',
                'tipo_cal': 'Externo',
                'condicion': 'En revisión',
                'cantidad_disponible': 3,
            }),
            content_type='application/json',
        )
        req.user = self.user
        resp = actualizar_herramienta_ajax(req)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content.decode('utf-8'))
        self.assertEqual(data['status'], 'success')

        self.h1.refresh_from_db()
        self.assertEqual(self.h1.descripcion, 'BALL GAGE')
        self.assertEqual(self.h1.estado_cal, 'Pendiente')
        self.assertEqual(self.h1.ultima_cal, date(2026, 5, 1))
        self.assertEqual(self.h1.proxima_cal, date(2026, 11, 1))
        self.assertEqual(self.h1.tipo_cal, 'Externo')
        self.assertEqual(self.h1.condicion, 'En revisión')
        self.assertEqual(self.h1.cantidad_disponible, 3)

    def test_agregar_y_eliminar_herramienta(self):
        url_add = reverse('herramientas:agregar_herramienta_ajax')
        req_dup = self.rf.post(
            url_add,
            data=json.dumps({
                'gage_nid': 'BA11.06202',
                'descripcion': 'BALL GAGE',
            }),
            content_type='application/json',
        )
        req_dup.user = self.user
        resp_dup = agregar_herramienta_ajax(req_dup)
        self.assertEqual(resp_dup.status_code, 400)

        req_ok = self.rf.post(
            url_add,
            data=json.dumps({
                'gage_nid': 'BA11.99999',
                'descripcion': 'BALL GAGE',
                'estado_cal': 'Aprobado',
                'ultima_cal': '2026-06-01',
                'proxima_cal': '2026-12-01',
                'tipo_cal': 'Interno',
                'condicion': 'Calibrado',
                'cantidad_disponible': 2,
            }),
            content_type='application/json',
        )
        req_ok.user = self.user
        resp_ok = agregar_herramienta_ajax(req_ok)
        self.assertEqual(resp_ok.status_code, 200, resp_ok.content.decode('utf-8'))
        nueva_id = json.loads(resp_ok.content.decode('utf-8'))['herramienta']['id_herramienta']
        self.assertTrue(herramientas.objects.filter(pk=nueva_id, gage_nid='BA11.99999').exists())

        req_del = self.rf.post(
            reverse('herramientas:eliminar_herramienta_ajax'),
            data=json.dumps({'id_herramienta': nueva_id}),
            content_type='application/json',
        )
        req_del.user = self.user
        resp_del = eliminar_herramienta_ajax(req_del)
        self.assertEqual(resp_del.status_code, 200)
        self.assertFalse(herramientas.objects.filter(pk=nueva_id).exists())
