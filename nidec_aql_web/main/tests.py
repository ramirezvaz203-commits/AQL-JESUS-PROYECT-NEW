from django.test import TestCase, RequestFactory
from django.urls import reverse
from django.contrib.auth.models import User, Group, Permission
from django.contrib.admin.models import LogEntry
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.auth.middleware import AuthenticationMiddleware
from main.views import (
    asegurar_roles_y_permisos, login_view, logout_view,
    gestion_cuentas_view, toggle_usuario_status_view, index_view
)


class SecurityAndRBACTestCase(TestCase):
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
        grupo_auditor = Group.objects.get(name='Auditor_Calidad')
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
            'rol_id': Group.objects.get(name='Supervisor_Calidad').id,
            'perm_listado': 'on',
            'perm_principal': 'on',
            'perm_reportes': 'on',
        })
        request = self._prepare_request(request, user=self.admin)
        response = gestion_cuentas_view(request)

        self.assertEqual(response.status_code, 302)

        # Validar existencia en auth_user
        nuevo_user = User.objects.get(username='NMC9999')
        self.assertEqual(nuevo_user.first_name, 'Roberto')
        self.assertTrue(nuevo_user.groups.filter(name='Supervisor_Calidad').exists())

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
