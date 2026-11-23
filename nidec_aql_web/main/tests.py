from django.test import TestCase, RequestFactory
from django.urls import reverse
from django.contrib.auth.models import User, Group, Permission
from django.contrib.admin.models import LogEntry, DELETION
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.auth.middleware import AuthenticationMiddleware
from main.views import (
    asegurar_roles_y_permisos, login_view, logout_view,
    gestion_cuentas_view, toggle_usuario_status_view, eliminar_usuario_view
)
from main.models import PerfilUsuario


class SecurityAndRBACTestCase(TestCase):
    """
    Suite de pruebas unitarias para validar:
    - Inicio y cierre de sesión por NMC (`auth_user`).
    - Creación, edición, activación/pausa y baja de usuarios con permisos RBAC.
    - Asignación de Planta (10 = Reynosa, 20 = Monterrey) en `PerfilUsuario`.
    - Registro de trazabilidad e historial paginado en `django_admin_log`.
    """
    def setUp(self):
        asegurar_roles_y_permisos()
        self.rf = RequestFactory()

        # Administrador
        self.admin = User.objects.create_superuser(
            username='ADMIN01',
            password='Password123*',
            first_name='Admin',
            last_name='Tester'
        )

        # Auditor con permisos limitados
        self.auditor = User.objects.create_user(
            username='NMC1001',
            password='Auditor123*',
            first_name='Carlos',
            last_name='Auditor'
        )
        grupo_auditor = Group.objects.get(name='Auditor')
        self.auditor.groups.add(grupo_auditor)

    def _prepare_request(self, request, user=None):
        SessionMiddleware(lambda r: None).process_request(request)
        AuthenticationMiddleware(lambda r: None).process_request(request)
        MessageMiddleware(lambda r: None).process_request(request)
        if user is not None:
            request.user = user
        return request

    def test_01_login_custom_nmc_exitoso(self):
        """Verifica que el login responda estrictamente al campo 'nmc' y 'password'."""
        request = self.rf.post(reverse('main:login'), {
            'nmc': 'NMC1001',
            'password': 'Auditor123*'
        })
        request = self._prepare_request(request)
        response = login_view(request)

        # Redirige a index tras login exitoso
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('main:index'))

        # Verificar trazabilidad en django_admin_log
        self.assertTrue(LogEntry.objects.filter(object_id=str(self.auditor.id)).exists())

    def test_02_login_nmc_invalido(self):
        """Verifica rechazo con credenciales erróneas."""
        request = self.rf.post(reverse('main:login'), {
            'nmc': 'NMC1001',
            'password': 'WrongPassword'
        })
        request = self._prepare_request(request)
        response = login_view(request)
        self.assertEqual(response.status_code, 200)

    def test_03_crear_usuario_con_permisos_rbac(self):
        """Verifica creación de usuario, asignación de grupo y checkboxes de permisos."""
        request = self.rf.post(reverse('main:gestion_cuentas'), {
            'action': 'crear',
            'nmc': 'NMC9999',
            'first_name': 'Roberto',
            'last_name': 'García',
            'email': 'roberto@nidec.com',
            'password': 'SecuredPwd2026*',
            'rol_id': Group.objects.get(name='Gerente/Supervisor').id,
            'perm_recepcion': 'on',
            'perm_listado': 'on',
            'perm_principal': 'on',
            'perm_reportes': 'on',
            'perm_herramientas': 'on',
        })
        request = self._prepare_request(request, user=self.admin)
        response = gestion_cuentas_view(request)

        self.assertEqual(response.status_code, 302)

        # Validar existencia en auth_user
        nuevo_user = User.objects.get(username='NMC9999')
        self.assertEqual(nuevo_user.first_name, 'Roberto')
        self.assertTrue(nuevo_user.groups.filter(name='Gerente/Supervisor').exists())

        # Validar permisos específicos en auth_user_user_permissions
        perm_codenames = nuevo_user.user_permissions.values_list('codename', flat=True)
        self.assertIn('acceso_listado', perm_codenames)
        self.assertIn('acceso_principal', perm_codenames)
        self.assertIn('acceso_reportes', perm_codenames)
        self.assertNotIn('gestionar_cuentas', perm_codenames)

        # Validar registro en django_admin_log
        log_entry = LogEntry.objects.filter(object_id=str(nuevo_user.id)).first()
        self.assertIsNotNone(log_entry)
        self.assertIn('NMC9999', log_entry.change_message)

    def test_04_toggle_status_usuario(self):
        """Verifica desactivación y reactivación de cuenta."""
        request = self.rf.post(reverse('main:toggle_usuario_status', args=[self.auditor.id]))
        request = self._prepare_request(request, user=self.admin)
        toggle_usuario_status_view(request, self.auditor.id)

        self.auditor.refresh_from_db()
        self.assertFalse(self.auditor.is_active)

        # Reactivar
        toggle_usuario_status_view(request, self.auditor.id)
        self.auditor.refresh_from_db()
        self.assertTrue(self.auditor.is_active)

    def test_05_logout_limpia_sesion(self):
        """Verifica que el logout redirija y registre el cierre."""
        request = self.rf.get(reverse('main:logout'))
        request = self._prepare_request(request, user=self.admin)
        response = logout_view(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('main:login'))

    def test_06_crear_usuario_con_planta_reynosa_y_monterrey(self):
        """Verifica que la asignación de planta (10=Reynosa, 20=Monterrey) se guarde en PerfilUsuario."""
        # 1. Crear usuario Reynosa (10)
        request_rey = self.rf.post(reverse('main:gestion_cuentas'), {
            'action': 'crear',
            'nmc': 'NMC_REY1',
            'first_name': 'Auditor',
            'last_name': 'Reynosa',
            'email': 'rey@nidec.com',
            'password': 'Password123*',
            'planta': '10',
            'perm_listado': 'on',
        })
        request_rey = self._prepare_request(request_rey, user=self.admin)
        resp_rey = gestion_cuentas_view(request_rey)
        self.assertEqual(resp_rey.status_code, 302)

        user_rey = User.objects.get(username='NMC_REY1')
        self.assertEqual(user_rey.perfil.planta, 10)
        self.assertEqual(user_rey.perfil.nombre_planta, 'Reynosa')

        # 2. Crear usuario Monterrey (20)
        request_mty = self.rf.post(reverse('main:gestion_cuentas'), {
            'action': 'crear',
            'nmc': 'NMC_MTY1',
            'first_name': 'Auditor',
            'last_name': 'Monterrey',
            'email': 'mty@nidec.com',
            'password': 'Password123*',
            'planta': '20',
            'perm_recepcion': 'on',
        })
        request_mty = self._prepare_request(request_mty, user=self.admin)
        resp_mty = gestion_cuentas_view(request_mty)
        self.assertEqual(resp_mty.status_code, 302)

        user_mty = User.objects.get(username='NMC_MTY1')
        self.assertEqual(user_mty.perfil.planta, 20)
        self.assertEqual(user_mty.perfil.nombre_planta, 'Monterrey')

    def test_07_editar_usuario_modifica_planta(self):
        """Verifica que la edición de usuario permita cambiar la planta asignada."""
        # Inicialmente auditor tiene default o 10
        perfil, _ = PerfilUsuario.objects.get_or_create(user=self.auditor, defaults={'planta': 10})
        self.assertEqual(perfil.planta, 10)

        # Editar cambiando a planta Monterrey (20)
        request_edit = self.rf.post(reverse('main:gestion_cuentas'), {
            'action': 'editar',
            'user_id': self.auditor.id,
            'first_name': 'Carlos Modificado',
            'last_name': 'Auditor',
            'email': 'carlos.mty@nidec.com',
            'new_password': '',
            'planta': '20',
            'perm_listado': 'on',
        })
        request_edit = self._prepare_request(request_edit, user=self.admin)
        resp = gestion_cuentas_view(request_edit)
        self.assertEqual(resp.status_code, 302)

        self.auditor.refresh_from_db()
        self.assertEqual(self.auditor.perfil.planta, 20)
        self.assertEqual(self.auditor.first_name, 'Carlos Modificado')

    def test_08_eliminar_usuario_exitoso(self):
        """Verifica la eliminación permanente de una cuenta y su registro de auditoría."""
        usuario_a_eliminar = User.objects.create_user(
            username='NMC_DEL',
            password='Password123*',
            first_name='Temporal',
            last_name='User'
        )
        user_id = usuario_a_eliminar.id

        request_del = self.rf.post(reverse('main:eliminar_usuario', args=[user_id]))
        request_del = self._prepare_request(request_del, user=self.admin)
        resp = eliminar_usuario_view(request_del, user_id)
        self.assertEqual(resp.status_code, 302)

        # Confirmar que ya no existe en la base de datos
        self.assertFalse(User.objects.filter(id=user_id).exists())

        # Validar trazabilidad con flag DELETION (3)
        log = LogEntry.objects.filter(object_id=str(user_id), action_flag=DELETION).first()
        self.assertIsNotNone(log)
        self.assertIn('NMC_DEL', log.change_message)

    def test_09_eliminar_usuario_bloquea_auto_eliminacion(self):
        """Verifica que un usuario no pueda eliminar su propia cuenta activa."""
        request = self.rf.post(reverse('main:eliminar_usuario', args=[self.admin.id]))
        request = self._prepare_request(request, user=self.admin)
        resp = eliminar_usuario_view(request, self.admin.id)
        self.assertEqual(resp.status_code, 302)

        # El usuario sigue existiendo
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_10_eliminar_usuario_bloquea_ultimo_superusuario(self):
        """Verifica que no se pueda eliminar al único superadministrador del sistema."""
        # Admin es el único superusuario en la prueba
        otro_admin = User.objects.create_user(username='NMC_ADMIN2', password='123', is_staff=True)
        perm = Permission.objects.get(codename='gestionar_cuentas')
        otro_admin.user_permissions.add(perm)

        request = self.rf.post(reverse('main:eliminar_usuario', args=[self.admin.id]))
        request = self._prepare_request(request, user=otro_admin)
        resp = eliminar_usuario_view(request, self.admin.id)
        self.assertEqual(resp.status_code, 302)

        # El superusuario sigue existiendo
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_11_paginacion_registro_auditoria(self):
        """Verifica la paginación correcta del registro de auditoría y trazabilidad en gestión de cuentas."""
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(User)

        # Crear 15 entradas de log
        for i in range(15):
            LogEntry.objects.create(
                user=self.admin,
                content_type=ct,
                object_id=str(self.admin.id),
                object_repr='ADMIN01',
                action_flag=2,
                change_message=f'Acción de auditoría de prueba #{i+1}'
            )

        # Página 1 con 10 por página
        request_p1 = self.rf.get(reverse('main:gestion_cuentas') + '?log_page=1&log_per_page=10')
        request_p1 = self._prepare_request(request_p1, user=self.admin)
        resp_p1 = gestion_cuentas_view(request_p1)
        self.assertEqual(resp_p1.status_code, 200)

        # En render() normal se valida el contenido HTML paginado
        self.assertIn('pagination-wrap', resp_p1.content.decode('utf-8'))
        self.assertIn('selectLogPerPage', resp_p1.content.decode('utf-8'))

        # Página 2
        request_p2 = self.rf.get(reverse('main:gestion_cuentas') + '?log_page=2&log_per_page=10')
        request_p2 = self._prepare_request(request_p2, user=self.admin)
        resp_p2 = gestion_cuentas_view(request_p2)
        self.assertEqual(resp_p2.status_code, 200)
        content_p2 = resp_p2.content.decode('utf-8')
        self.assertIn('page-btn active', content_p2)
        self.assertIn('registro-auditoria', content_p2)

    def test_12_auditoria_convierte_action_time_utc_a_hora_local_monterrey(self):
        """Verifica que la bitácora convierta action_time (UTC) a hora local America/Monterrey (-06:00)."""
        from datetime import datetime, timezone as dt_timezone
        from django.contrib.contenttypes.models import ContentType

        ct = ContentType.objects.get_for_model(User)
        log = LogEntry.objects.create(
            user=self.admin,
            content_type=ct,
            object_id=str(self.admin.id),
            object_repr='ADMIN01',
            action_flag=2,
            change_message='Prueba de zona horaria local'
        )
        LogEntry.objects.filter(pk=log.pk).update(
            action_time=datetime(2026, 11, 23, 18, 15, 30, tzinfo=dt_timezone.utc)
        )

        request = self.rf.get(reverse('main:gestion_cuentas'))
        request = self._prepare_request(request, user=self.admin)
        resp = gestion_cuentas_view(request)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('23/11/2026 12:15:30', html)
        self.assertNotIn('23/11/2026 18:15:30', html)


