/**
 * =============================================================================
 * NIDEC MOTORES REYNOSA - MODO OSCURO GLOBAL (DARK THEME CONTROLLER)
 * Control de tema, persistencia en localStorage y sincronización de switch
 * =============================================================================
 */

(function () {
    const STORAGE_KEY = 'aql_theme';

    /**
     * Aplica el tema inmediatamente al elemento raíz <html>
     */
    function aplicarTema(tema) {
        if (tema === 'dark') {
            document.documentElement.setAttribute('data-theme', 'dark');
        } else {
            document.documentElement.removeAttribute('data-theme');
        }

        // Actualizar todos los switches en la página
        const switches = document.querySelectorAll('.theme-switch-input, #themeSwitchCheckbox');
        switches.forEach(sw => {
            sw.checked = (tema === 'dark');
        });

        // Actualizar etiquetas si existen
        const labels = document.querySelectorAll('.theme-switch-label');
        labels.forEach(lbl => {
            lbl.textContent = (tema === 'dark') ? 'Oscuro' : 'Claro';
        });

        // Disparar evento para componentes que requieran escuchar el cambio
        window.dispatchEvent(new CustomEvent('aqlThemeChanged', { detail: { theme: tema } }));
    }

    /**
     * Alterna entre modo claro y oscuro
     */
    window.toggleDarkTheme = function (activarOscuro) {
        const nuevoTema = activarOscuro ? 'dark' : 'light';
        localStorage.setItem(STORAGE_KEY, nuevoTema);
        aplicarTema(nuevoTema);
    };

    /**
     * Obtiene el tema guardado o el preferido por el sistema
     */
    function obtenerTemaGuardado() {
        const guardado = localStorage.getItem(STORAGE_KEY);
        if (guardado) {
            return guardado;
        }
        // Si el usuario no ha elegido aún, verificar preferencia del sistema operativo
        if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
            return 'dark';
        }
        return 'light';
    }

    // 1. Aplicación inmediata para evitar parpadeos
    const temaInicial = obtenerTemaGuardado();
    aplicarTema(temaInicial);

    // 2. Al cargar el DOM, inicializar los listeners
    document.addEventListener('DOMContentLoaded', function () {
        aplicarTema(obtenerTemaGuardado());

        // Inyectar switch flotante automático si la página no cuenta con uno en su barra superior
        const switchExistente = document.querySelector('.theme-switch-wrapper');
        if (!switchExistente && !document.querySelector('.floating-theme-toggle')) {
            const floatingDiv = document.createElement('div');
            floatingDiv.className = 'floating-theme-toggle';
            floatingDiv.innerHTML = `
                <div class="theme-switch-wrapper" title="Alternar Modo Oscuro / Modo Claro" style="background: rgba(15, 23, 42, 0.85); padding: 5px 10px;">
                    <label class="theme-switch" for="floatingThemeSwitch">
                        <input type="checkbox" id="floatingThemeSwitch" class="theme-switch-input" onchange="toggleDarkTheme(this.checked)" ${temaInicial === 'dark' ? 'checked' : ''}>
                        <span class="theme-switch-slider">
                            <span class="theme-switch-icon">☀️</span>
                            <span class="theme-switch-icon">🌙</span>
                        </span>
                    </label>
                    <span class="theme-switch-label" style="font-size: 11px; font-weight: 700; color: #ffffff;">${temaInicial === 'dark' ? 'Oscuro' : 'Claro'}</span>
                </div>
            `;
            document.body.appendChild(floatingDiv);
        }
    });

})();

