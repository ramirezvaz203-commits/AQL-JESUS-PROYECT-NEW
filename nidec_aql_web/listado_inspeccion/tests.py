from datetime import datetime, timedelta
from django.test import TestCase, Client
from django.contrib.auth.models import User, Permission
from django.urls import reverse
from django.utils import timezone
from listado_inspeccion.models import (
    MaterialInspec,
    tblrec_catalogonp,
    tblrec_partprov
)
from reportes.models import RegistroInspeccion


class ListadoInspeccionTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        from django.db import connection
        with connection.schema_editor() as editor:
            for modelo in [tblrec_catalogonp, tblrec_partprov, MaterialInspec, RegistroInspeccion]:
                try:
                    editor.create_model(modelo)
                except Exception:
                    pass
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        from django.db import connection
        with connection.schema_editor() as editor:
            for modelo in [RegistroInspeccion, MaterialInspec, tblrec_partprov, tblrec_catalogonp]:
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
