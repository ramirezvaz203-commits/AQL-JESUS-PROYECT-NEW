/**
 * =============================================================================
 * NIDEC MOTORES REYNOSA - MODO OSCURO GLOBAL (DESHABILITADO)
 * Modo oscuro deshabilitado en el sistema: fuerza tema claro en todo momento.
 * =============================================================================
 */

(function () {
    const STORAGE_KEY = 'aql_theme';

    /**
     * Desactiva el modo oscuro y fuerza el tema claro estándar
     */
    function desactivarModoOscuro() {
        try {
            localStorage.removeItem(STORAGE_KEY);
            localStorage.setItem(STORAGE_KEY, 'light');
        } catch (e) {}

        if (document.documentElement) {
            document.documentElement.removeAttribute('data-theme');
        }
        if (document.body) {
            document.body.classList.remove('dark-theme');
        }
    }

    // 1. Ejecución inmediata para evitar parpadeos
    desactivarModoOscuro();

    // 2. Al cargar el DOM, asegurar que se mantenga tema claro y remover cualquier switch existente
    document.addEventListener('DOMContentLoaded', function () {
        desactivarModoOscuro();

        // Ocultar y remover switches de modo oscuro si persistieran
        const switches = document.querySelectorAll('.theme-switch-wrapper, .floating-theme-toggle');
        switches.forEach(function (el) {
            el.remove();
        });
    });

    // Función vacía para compatibilidad si algún componente la invoca
    window.toggleDarkTheme = function () {
        desactivarModoOscuro();
    };
})();
