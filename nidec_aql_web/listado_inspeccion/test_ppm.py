"""
Pruebas unitarias para el cálculo de Partes Por Millón (PPM) y porcentajes de rechazo AQL C=0.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from listado_inspeccion.utils import calcular_ppm_y_porcentaje, calcular_metricas_rechazo


class TestCalculoPPM(unittest.TestCase):

    def test_ejemplo_guia_usuario(self):
        """
        Guía del usuario:
        1 pieza defectuosa en una muestra de 22 piezas.
        Proporción: 1 / 22 = 0.045454545...
        PPM: 0.04545454... * 1,000,000 = 45,454.55 (redondeado a 2 decimales).
        Porcentaje: 0.04545454... * 100 = 4.55% (redondeado a 2 decimales).
        """
        ppm, porcentaje = calcular_ppm_y_porcentaje(1, 22, decimales=2)
        self.assertEqual(ppm, 45454.55)
        self.assertEqual(porcentaje, 4.55)

    def test_sin_defectos(self):
        """0 defectos deben dar 0.0 PPM y 0.0%."""
        ppm, porcentaje = calcular_ppm_y_porcentaje(0, 50, decimales=2)
        self.assertEqual(ppm, 0.0)
        self.assertEqual(porcentaje, 0.0)

    def test_muestra_cero_o_invalida(self):
        """Muestra 0 o negativa no debe causar división por cero."""
        self.assertEqual(calcular_ppm_y_porcentaje(5, 0), (0.0, 0.0))
        self.assertEqual(calcular_ppm_y_porcentaje(5, -10), (0.0, 0.0))
        self.assertEqual(calcular_ppm_y_porcentaje(5, None), (0.0, 0.0))
        self.assertEqual(calcular_ppm_y_porcentaje(None, 20), (0.0, 0.0))
        self.assertEqual(calcular_ppm_y_porcentaje('invalid', 'sample'), (0.0, 0.0))

    def test_metricas_rechazo_solo_visuales(self):
        """
        Caso de la captura de pantalla:
        0 medibles en muestra 22.
        4 visuales en muestra 50.
        PPM Visual: 4 / 50 * 1,000,000 = 80,000.00 PPM.
        % Visual: 4 / 50 * 100 = 8.00%.
        PPM Total = 80,000.00 PPM.
        % Total = 8.00%.
        """
        res = calcular_metricas_rechazo(
            malos_medibles=0,
            muestra_medible=22,
            malos_visuales=4,
            muestra_visual=50,
            decimales=2
        )
        self.assertEqual(res['ppm_medible'], 0.0)
        self.assertEqual(res['pct_medible'], 0.0)
        self.assertEqual(res['ppm_visual'], 80000.0)
        self.assertEqual(res['pct_visual'], 8.0)
        self.assertEqual(res['ppm_total'], 80000.0)
        self.assertEqual(res['pct_total'], 8.0)
        self.assertEqual(res['malos_medibles'], 0)
        self.assertEqual(res['malos_visuales'], 4)
        self.assertEqual(res['total_defectos'], 4)

    def test_metricas_rechazo_ambos_defectos(self):
        """
        Ambos tienen defectos:
        1 medible en muestra 22 -> 45454.55 PPM, 4.55%
        2 visuales en muestra 40 -> 50000.00 PPM, 5.00%
        Total: 95454.55 PPM, 9.55%
        """
        res = calcular_metricas_rechazo(
            malos_medibles=1,
            muestra_medible=22,
            malos_visuales=2,
            muestra_visual=40,
            decimales=2
        )
        self.assertEqual(res['ppm_medible'], 45454.55)
        self.assertEqual(res['pct_medible'], 4.55)
        self.assertEqual(res['ppm_visual'], 50000.0)
        self.assertEqual(res['pct_visual'], 5.0)
        self.assertEqual(res['ppm_total'], 95454.55)
        self.assertEqual(res['pct_total'], 9.55)
        self.assertEqual(res['total_defectos'], 3)

    def test_decimales_personalizados(self):
        """Verifica redondeo con 4 decimales según el ejemplo original (4.5455%)."""
        ppm, pct = calcular_ppm_y_porcentaje(1, 22, decimales=4)
        self.assertEqual(ppm, 45454.5455)
        self.assertEqual(pct, 4.5455)


if __name__ == '__main__':
    unittest.main()
