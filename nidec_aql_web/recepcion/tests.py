"""
=============================================================================
PRUEBAS UNITARIAS: RECEPCIÓN E IMPORTACIONES DE ALMACÉN (recepcion)
=============================================================================
Valida las reglas de seguridad de los endpoints AJAX de edición en línea
(bloqueo de modificación del campo Item, validación estricta de prioridad
y planta/tipo) y el análisis individual de filas repetidas en archivos Excel.
=============================================================================
"""

from django.test import TestCase, RequestFactory
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
import json
from unittest.mock import patch

import pandas as pd

from recepcion.views import api_actualizar_material, api_analizar_archivo_excel


class RecepcionSecurityAndValidationTestCase(TestCase):
    """Suite de pruebas para validación de seguridad y previsualización de Excel."""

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

    def test_06_analisis_mantiene_filas_repetidas_separadas(self):
        """Cada fila repetida debe aparecer de forma independiente para asignarle prioridad y planta."""
        archivo = SimpleUploadedFile('materiales.xlsx', b'contenido')
        request = self.rf.post(
            reverse('recepcion:api_analizar_archivo'),
            {'archivo_excel': archivo}
        )
        dataframe = pd.DataFrame({
            'Item': ['PARTE-1', 'PARTE-1', 'PARTE-2'],
            'Quantity': [10, 20, 30],
            'Supplier': ['Proveedor A', 'Proveedor B', 'Proveedor C'],
        })

        with patch('recepcion.views.pd.read_excel', return_value=dataframe):
            response = api_analizar_archivo_excel(request)

        data = json.loads(response.content.decode('utf-8'))
        self.assertEqual(data['total_partes'], 2)
        self.assertEqual(data['total_filas'], 3)
        self.assertEqual([fila['item'] for fila in data['filas']], ['PARTE-1', 'PARTE-1', 'PARTE-2'])
        self.assertEqual([fila['indice'] for fila in data['filas']], [0, 1, 2])
        self.assertEqual([fila['cantidad'] for fila in data['filas']], [10, 20, 30])
        self.assertEqual([fila['proveedor'] for fila in data['filas']], [
            'Proveedor A', 'Proveedor B', 'Proveedor C'
        ])
