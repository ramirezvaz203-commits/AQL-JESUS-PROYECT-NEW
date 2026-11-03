"""
=============================================================================
PRUEBAS UNITARIAS: CÁLCULO DE PARTES POR MILLÓN (PPM) Y PORCENTAJES AQL C=0
=============================================================================
Verifica las fórmulas estadísticas de `calcular_ppm_y_porcentaje` y
`calcular_metricas_rechazo` (proporción individual por tipo de característica
y proporción global sobre la muestra combinada `muestra_medible + muestra_visual`).
=============================================================================
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from listado_inspeccion.utils import calcular_ppm_y_porcentaje, calcular_metricas_rechazo


class TestCalculoPPM(unittest.TestCase):
    """Suite de pruebas para cálculos matemáticos de PPMs y porcentajes de rechazo."""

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
        Caso de defectos solo visuales:
        0 medibles en muestra 22 -> 0.00 PPM, 0.00%.
        4 visuales en muestra 50 -> 80,000.00 PPM, 8.00%.
        Total acumulado sobre muestra combinada (4 / (22 + 50) = 4 / 72):
        PPM Total = 55,555.56 PPM, % Total = 5.56%.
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
        self.assertEqual(res['ppm_total'], 55555.56)
        self.assertEqual(res['pct_total'], 5.56)
        self.assertEqual(res['malos_medibles'], 0)
        self.assertEqual(res['malos_visuales'], 4)
        self.assertEqual(res['total_defectos'], 4)

    def test_metricas_rechazo_ambos_defectos(self):
        """
        Ambos tienen defectos:
        1 medible en muestra 22 -> 45,454.55 PPM, 4.55%
        2 visuales en muestra 40 -> 50,000.00 PPM, 5.00%
        Total sobre muestra combinada (3 / (22 + 40) = 3 / 62):
        48,387.10 PPM, 4.84%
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
        self.assertEqual(res['ppm_total'], 48387.1)
        self.assertEqual(res['pct_total'], 4.84)
        self.assertEqual(res['total_defectos'], 3)

    def test_decimales_personalizados(self):
        """Verifica redondeo con 4 decimales según el ejemplo original (4.5455%)."""
        ppm, pct = calcular_ppm_y_porcentaje(1, 22, decimales=4)
        self.assertEqual(ppm, 45454.5455)
        self.assertEqual(pct, 4.5455)


if __name__ == '__main__':
    unittest.main()
