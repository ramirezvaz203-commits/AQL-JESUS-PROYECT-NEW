/**
 * ==============================================================================
 * NIDEC MOTORES REYNOSA - COLA DE INSPECCIÓN Y PRIORIDADES AQL
 * Lógica Frontend: Selección Interactiva, Filtros en Vivo y Redirección
 * ==============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    const cajaId = document.getElementById('caja_id');
    const cajaItem = document.getElementById('caja_item');
    const btnInspeccionar = document.getElementById('btn_inspeccionar');
    const chipPrioridad = document.getElementById('chip-prioridad');
    const badgePrioridad = document.getElementById('badge-prioridad-sel');
    const textoEstado = document.getElementById('texto-estado-seleccion');

    const inputFiltro = document.getElementById('input-filtro-tabla');
    const selectFiltroPrioridad = document.getElementById('select-filtro-prioridad');
    const conteoFiltrados = document.getElementById('conteo-filtrados');

    /**
     * Carga un registro seleccionado en la tarjeta de control superior
     * y resalta visualmente la fila en la tabla.
     */
    window.cargarRegistro = function (idPrincipal, itemNum, prioridad) {
        if (!cajaId || !cajaItem) return;

        cajaId.value = idPrincipal || '';
        cajaItem.value = itemNum || '';

        // Habilitar botón de inspección
        if (btnInspeccionar) {
            btnInspeccionar.disabled = false;
        }

        // Mostrar u ocultar chip de prioridad
        if (chipPrioridad && badgePrioridad) {
            chipPrioridad.style.display = 'flex';
            if (String(prioridad) === '1') {
                badgePrioridad.textContent = '🔥 URGENTE';
                badgePrioridad.className = 'badge-prioridad prioridad-urgente';
            } else {
                badgePrioridad.textContent = 'NORMAL';
                badgePrioridad.className = 'badge-prioridad prioridad-normal';
            }
        }

        if (textoEstado) {
            textoEstado.innerHTML = `<strong style="color: var(--nidec-green-dark)">Lote #${idPrincipal} (${itemNum}) seleccionado.</strong> Presione 'Iniciar Inspección Física'.`;
        }

        // Resaltado de fila activa en la tabla
        document.querySelectorAll('.fila-proceso').forEach(tr => tr.classList.remove('fila-activa'));
        const filaActual = document.getElementById(`fila-${idPrincipal}`);
        if (filaActual) {
            filaActual.classList.add('fila-activa');
        }
    };

    /**
     * Limpia la selección actual y desactiva el botón de inspección.
     */
    window.limpiarSeleccion = function () {
        if (cajaId) cajaId.value = '';
        if (cajaItem) cajaItem.value = '';
        if (btnInspeccionar) btnInspeccionar.disabled = true;
        if (chipPrioridad) chipPrioridad.style.display = 'none';
        if (textoEstado) {
            textoEstado.textContent = 'Haga clic en una fila de la tabla para activar la inspección';
        }
        document.querySelectorAll('.fila-proceso').forEach(tr => tr.classList.remove('fila-activa'));
    };

    /**
     * Redirige directamente a la pantalla de inspección física para un ID dado.
     */
    window.iniciarInspeccionDirecta = function (id) {
        if (!id) return;
        if (!btnInspeccionar) return;
        const urlBase = btnInspeccionar.getAttribute('data-url-base') || '';
        if (urlBase) {
            const urlDestino = urlBase.replace('/0/', `/${id}/`);
            window.location.href = urlDestino;
        }
    };

    // Evento del botón principal de inspección
    if (btnInspeccionar) {
        btnInspeccionar.addEventListener('click', function () {
            const idSeleccionado = cajaId ? cajaId.value.trim() : '';
            if (idSeleccionado) {
                iniciarInspeccionDirecta(idSeleccionado);
            } else {
                alert("Por favor seleccione un lote de la lista antes de iniciar la inspección.");
            }
        });
    }

    /**
     * Filtro interactivo en tiempo real por texto y por prioridad.
     */
    function aplicarFiltros() {
        const texto = inputFiltro ? inputFiltro.value.trim().toLowerCase() : '';
        const prioridadFiltro = selectFiltroPrioridad ? selectFiltroPrioridad.value : 'todos';
        const filas = document.querySelectorAll('.fila-proceso');

        let visibles = 0;

        filas.forEach(fila => {
            const item = (fila.dataset.item || '').toLowerCase();
            const supplier = (fila.dataset.supplier || '').toLowerCase();
            const subitem = (fila.dataset.subitem || '').toLowerCase();
            const id = (fila.dataset.id || '').toLowerCase();
            const prioridad = String(fila.dataset.prioridad || '');

            const coincideTexto = !texto || item.includes(texto) || supplier.includes(texto) || subitem.includes(texto) || id.includes(texto);
            let coincidePrioridad = true;

            if (prioridadFiltro === 'urgente') {
                coincidePrioridad = (prioridad === '1');
            } else if (prioridadFiltro === 'normal') {
                coincidePrioridad = (prioridad !== '1');
            }

            if (coincideTexto && coincidePrioridad) {
                fila.style.display = '';
                visibles++;
            } else {
                fila.style.display = 'none';
            }
        });

        if (conteoFiltrados) {
            conteoFiltrados.textContent = visibles;
        }
    }

    if (inputFiltro) {
        inputFiltro.addEventListener('input', aplicarFiltros);
    }
    if (selectFiltroPrioridad) {
        selectFiltroPrioridad.addEventListener('change', aplicarFiltros);
    }
});
