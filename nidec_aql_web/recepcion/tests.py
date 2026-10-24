from django.test import TestCase, RequestFactory
from django.urls import reverse
import json
from recepcion.views import api_actualizar_material


class RecepcionSecurityAndValidationTestCase(TestCase):
    def setUp(self):
        self.rf = RequestFactory()

    def test_01_bloqueo_estricto_modificacion_item(self):
        """Verifica que cualquier intento de modificar el campo 'Item' sea rechazado con 403."""
        payload = {
            'id': 123,
            'campo': 'Item',
            'valor': 'NUEVO_ITEM_HACK'
        }
        request = self.rf.post(
            reverse('recepcion:api_actualizar_material'),
            data=json.dumps(payload),
            content_type='application/json'
        )
        response = api_actualizar_material(request)

        self.assertEqual(response.status_code, 403)
        data = json.loads(response.content.decode('utf-8'))
        self.assertEqual(data.get('status'), 'error')
        self.assertIn('protegido', data.get('mensaje', '').lower())

    def test_02_bloqueo_modificacion_item_case_insensitive(self):
        """Verifica que variantes como 'item' o 'ITEM' también sean bloqueadas."""
        for variante in ['item', 'ITEM', 'Item']:
            payload = {
                'id': 123,
                'campo': variante,
                'valor': 'VALOR_PROHIBIDO'
            }
            request = self.rf.post(
                reverse('recepcion:api_actualizar_material'),
                data=json.dumps(payload),
                content_type='application/json'
            )
            response = api_actualizar_material(request)
            self.assertEqual(response.status_code, 403)

    def test_03_validacion_prioridad_invalida(self):
        """Verifica que valores de prioridad distintos de 1 y 2 sean rechazados con 400."""
        payload = {
            'id': 123,
            'campo': 'Prioridad',
            'valor': 99
        }
        request = self.rf.post(
            reverse('recepcion:api_actualizar_material'),
            data=json.dumps(payload),
            content_type='application/json'
        )
        response = api_actualizar_material(request)
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content.decode('utf-8'))
        self.assertIn('Prioridad inválida', data.get('mensaje', ''))

    def test_04_validacion_tipo_invalido(self):
        """Verifica que valores de tipo / planta distintos de 10 y 20 sean rechazados con 400."""
        payload = {
            'id': 123,
            'campo': 'tipo',
            'valor': 50
        }
        request = self.rf.post(
            reverse('recepcion:api_actualizar_material'),
            data=json.dumps(payload),
            content_type='application/json'
        )
        response = api_actualizar_material(request)
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content.decode('utf-8'))
        self.assertIn('Tipo', data.get('mensaje', ''))
        self.assertIn('10', data.get('mensaje', ''))

    def test_05_campo_no_permitido_o_protegido(self):
        """Verifica que campos no autorizados (ej: id, DateT, script) sean rechazados con 400."""
        payload = {
            'id': 123,
            'campo': 'campo_inventado',
            'valor': 'hack'
        }
        request = self.rf.post(
            reverse('recepcion:api_actualizar_material'),
            data=json.dumps(payload),
            content_type='application/json'
        )
        response = api_actualizar_material(request)
        self.assertEqual(response.status_code, 400)
