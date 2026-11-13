/**
 * ==============================================================================
 * NIDEC MOTORES REYNOSA - COLA DE INSPECCIÓN Y PRIORIDADES AQL
 * Lógica Frontend: Selección Interactiva, Filtros Desplegables en Vivo y Paginación
 * ==============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    // --------------------------------------------------------------------------
    // 1. Elementos del Panel de Selección Superior
    // --------------------------------------------------------------------------
    const cajaId = document.getElementById('caja_id');
    const cajaItem = document.getElementById('caja_item');
    const btnInspeccionar = document.getElementById('btn_inspeccionar');
    const chipPrioridad = document.getElementById('chip-prioridad');
    const badgePrioridad = document.getElementById('badge-prioridad-sel');
    const textoEstado = document.getElementById('texto-estado-seleccion');

    // --------------------------------------------------------------------------
    // 2. Elementos de Filtros de la Tabla
    // --------------------------------------------------------------------------
    const inputFiltro = document.getElementById('input-filtro-tabla');
    const selectFiltroPrioridad = document.getElementById('select-filtro-prioridad');
    const selectFiltroProveedor = document.getElementById('select-filtro-proveedor');
    const selectFiltroItem = document.getElementById('select-filtro-item');
    const selectFiltroUom = document.getElementById('select-filtro-uom');
    const selectFiltroFecha = document.getElementById('select-filtro-fecha');
    const btnLimpiarFiltros = document.getElementById('btn-limpiar-filtros');
    const conteoFiltrados = document.getElementById('conteo-filtrados');

    // --------------------------------------------------------------------------
    // 3. Elementos de Paginación
    // --------------------------------------------------------------------------
    const selectTamanoPagina = document.getElementById('select-tamano-pagina');
    const btnPagPrimero = document.getElementById('btn-pag-primero');
    const btnPagAnterior = document.getElementById('btn-pag-anterior');
    const btnPagSiguiente = document.getElementById('btn-pag-siguiente');
    const btnPagUltimo = document.getElementById('btn-pag-ultimo');
    const contenedorPagNumeros = document.getElementById('paginacion-numeros');
    const pagInicio = document.getElementById('pag-inicio');
    const pagFin = document.getElementById('pag-fin');
    const pagTotalLotes = document.getElementById('pag-total-lotes');

    // Estado interno de paginación y filtrado
    let paginaActual = 1;
    let filasCoincidentes = [];

    // --------------------------------------------------------------------------
    // 4. Extracción dinámica de opciones para los desplegables desde la tabla
    // --------------------------------------------------------------------------
    function poblarDesplegablesDesdeTabla() {
        const filas = document.querySelectorAll('#tbody-proceso .fila-proceso');
        const proveedores = new Set();
        const items = new Set();
        const uoms = new Set();
        const fechas = new Set();

        filas.forEach(fila => {
            const proveedor = (fila.dataset.supplier || '').trim();
            const item = (fila.dataset.item || '').trim();
            const uom = (fila.dataset.uom || '').trim();
            const fecha = (fila.dataset.fecha || '').trim();

            if (proveedor && proveedor !== '---') proveedores.add(proveedor);
            if (item && item !== '---') items.add(item);
            if (uom && uom !== '---') uoms.add(uom);
            if (fecha && fecha !== '---') fechas.add(fecha);
        });

        // Poblar Proveedores
        if (selectFiltroProveedor) {
            Array.from(proveedores).sort((a, b) => a.localeCompare(b)).forEach(prov => {
                const opt = document.createElement('option');
                opt.value = prov;
                opt.textContent = prov;
                selectFiltroProveedor.appendChild(opt);
            });
        }

        // Poblar Números de Parte
        if (selectFiltroItem) {
            Array.from(items).sort((a, b) => a.localeCompare(b)).forEach(it => {
                const opt = document.createElement('option');
                opt.value = it;
                opt.textContent = it;
                selectFiltroItem.appendChild(opt);
            });
        }

        // Poblar UOM
        if (selectFiltroUom) {
            Array.from(uoms).sort((a, b) => a.localeCompare(b)).forEach(u => {
                const opt = document.createElement('option');
                opt.value = u;
                opt.textContent = u;
                selectFiltroUom.appendChild(opt);
            });
        }

        // Poblar Fechas
        if (selectFiltroFecha) {
            Array.from(fechas).sort().forEach(f => {
                const opt = document.createElement('option');
                opt.value = f;
                opt.textContent = f;
                selectFiltroFecha.appendChild(opt);
            });
        }
    }

    // --------------------------------------------------------------------------
    // 5. Motor de Filtrado Multicriterio
    // --------------------------------------------------------------------------
    function aplicarFiltros(resetearPagina = true) {
        if (resetearPagina) {
            paginaActual = 1;
        }

        const texto = inputFiltro ? inputFiltro.value.trim().toLowerCase() : '';
        const prioridadFiltro = selectFiltroPrioridad ? selectFiltroPrioridad.value : 'todos';
        const proveedorFiltro = selectFiltroProveedor ? selectFiltroProveedor.value.toLowerCase() : '';
        const itemFiltro = selectFiltroItem ? selectFiltroItem.value.toLowerCase() : '';
        const uomFiltro = selectFiltroUom ? selectFiltroUom.value.toLowerCase() : '';
        const fechaFiltro = selectFiltroFecha ? selectFiltroFecha.value.trim() : '';

        const todasLasFilas = Array.from(document.querySelectorAll('#tbody-proceso .fila-proceso'));

        filasCoincidentes = todasLasFilas.filter(fila => {
            const item = (fila.dataset.item || '').toLowerCase();
            const supplier = (fila.dataset.supplier || '').toLowerCase();
            const subitem = (fila.dataset.subitem || '').toLowerCase();
            const id = (fila.dataset.id || '').toLowerCase();
            const prioridad = String(fila.dataset.prioridad || '');
            const uom = (fila.dataset.uom || '').toLowerCase();
            const fecha = (fila.dataset.fecha || '').trim();

            // 1. Coincidencia de Texto General
            const coincideTexto = !texto || item.includes(texto) || supplier.includes(texto) || subitem.includes(texto) || id.includes(texto);
            if (!coincideTexto) return false;

            // 2. Coincidencia de Prioridad
            if (prioridadFiltro === 'urgente' && prioridad !== '1') return false;
            if (prioridadFiltro === 'normal' && prioridad === '1') return false;

            // 3. Coincidencia de Proveedor
            if (proveedorFiltro && supplier !== proveedorFiltro) return false;

            // 4. Coincidencia de Número de Parte
            if (itemFiltro && item !== itemFiltro) return false;

            // 5. Coincidencia de UOM
            if (uomFiltro && uom !== uomFiltro) return false;

            // 6. Coincidencia de Fecha
            if (fechaFiltro && fecha !== fechaFiltro) return false;

            return true;
        });

        actualizarPaginacion();
    }

    // --------------------------------------------------------------------------
    // 6. Motor de Paginación Dinámica
    // --------------------------------------------------------------------------
    function actualizarPaginacion() {
        const total = filasCoincidentes.length;
        const valorTamano = selectTamanoPagina ? selectTamanoPagina.value : '10';
        const porPagina = (valorTamano === 'todos') ? total : (parseInt(valorTamano, 10) || 10);

        const totalPaginas = (porPagina >= total || total === 0) ? 1 : Math.ceil(total / porPagina);

        if (paginaActual > totalPaginas) {
            paginaActual = totalPaginas;
        }
        if (paginaActual < 1) {
            paginaActual = 1;
        }

        const inicioIdx = (valorTamano === 'todos') ? 0 : (paginaActual - 1) * porPagina;
        const finIdx = (valorTamano === 'todos') ? total : Math.min(inicioIdx + porPagina, total);

        // Ocultar todas las filas
        const todasLasFilas = document.querySelectorAll('#tbody-proceso .fila-proceso');
        todasLasFilas.forEach(f => f.style.display = 'none');

        // Mostrar solo las filas de la página actual
        for (let i = inicioIdx; i < finIdx; i++) {
            if (filasCoincidentes[i]) {
                filasCoincidentes[i].style.display = '';
            }
        }

        // Estado vacío por filtros
        const filaSinFiltros = document.getElementById('fila-sin-filtros');
        if (filaSinFiltros) {
            filaSinFiltros.style.display = (total === 0 && todasLasFilas.length > 0) ? '' : 'none';
        }

        // Actualizar indicadores numéricos
        if (conteoFiltrados) conteoFiltrados.textContent = total;
        if (pagTotalLotes) pagTotalLotes.textContent = total;
        if (pagInicio) pagInicio.textContent = (total === 0) ? 0 : (inicioIdx + 1);
        if (pagFin) pagFin.textContent = finIdx;

        // Renderizar botones de paginación
        renderizarBotonesPaginacion(totalPaginas);
    }

    function renderizarBotonesPaginacion(totalPaginas) {
        if (!contenedorPagNumeros) return;
        contenedorPagNumeros.innerHTML = '';

        // Habilitar / deshabilitar botones extremos
        if (btnPagPrimero) btnPagPrimero.disabled = (paginaActual <= 1);
        if (btnPagAnterior) btnPagAnterior.disabled = (paginaActual <= 1);
        if (btnPagSiguiente) btnPagSiguiente.disabled = (paginaActual >= totalPaginas);
        if (btnPagUltimo) btnPagUltimo.disabled = (paginaActual >= totalPaginas);

        // Construir rango inteligente de páginas a mostrar
        const maxBotones = 5;
        let inicio = Math.max(1, paginaActual - Math.floor(maxBotones / 2));
        let fin = Math.min(totalPaginas, inicio + maxBotones - 1);

        if (fin - inicio + 1 < maxBotones) {
            inicio = Math.max(1, fin - maxBotones + 1);
        }

        if (inicio > 1) {
            crearBotonNumero(1);
            if (inicio > 2) {
                const puntos = document.createElement('span');
                puntos.className = 'pag-puntos';
                puntos.textContent = '...';
                contenedorPagNumeros.appendChild(puntos);
            }
        }

        for (let p = inicio; p <= fin; p++) {
            crearBotonNumero(p);
        }

        if (fin < totalPaginas) {
            if (fin < totalPaginas - 1) {
                const puntos = document.createElement('span');
                puntos.className = 'pag-puntos';
                puntos.textContent = '...';
                contenedorPagNumeros.appendChild(puntos);
            }
            crearBotonNumero(totalPaginas);
        }
    }

    function crearBotonNumero(p) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = `btn-pag ${p === paginaActual ? 'pag-activa' : ''}`;
        btn.textContent = p;
        btn.addEventListener('click', function () {
            paginaActual = p;
            actualizarPaginacion();
        });
        contenedorPagNumeros.appendChild(btn);
    }

    // --------------------------------------------------------------------------
    // 7. Eventos de Paginación y Controles
    // --------------------------------------------------------------------------
    if (btnPagPrimero) {
        btnPagPrimero.addEventListener('click', function () {
            if (paginaActual > 1) {
                paginaActual = 1;
                actualizarPaginacion();
            }
        });
    }

    if (btnPagAnterior) {
        btnPagAnterior.addEventListener('click', function () {
            if (paginaActual > 1) {
                paginaActual--;
                actualizarPaginacion();
            }
        });
    }

    if (btnPagSiguiente) {
        btnPagSiguiente.addEventListener('click', function () {
            const valorTamano = selectTamanoPagina ? selectTamanoPagina.value : '10';
            const porPagina = (valorTamano === 'todos') ? filasCoincidentes.length : (parseInt(valorTamano, 10) || 10);
            const totalPaginas = Math.ceil(filasCoincidentes.length / porPagina) || 1;
            if (paginaActual < totalPaginas) {
                paginaActual++;
                actualizarPaginacion();
            }
        });
    }

    if (btnPagUltimo) {
        btnPagUltimo.addEventListener('click', function () {
            const valorTamano = selectTamanoPagina ? selectTamanoPagina.value : '10';
            const porPagina = (valorTamano === 'todos') ? filasCoincidentes.length : (parseInt(valorTamano, 10) || 10);
            const totalPaginas = Math.ceil(filasCoincidentes.length / porPagina) || 1;
            if (paginaActual < totalPaginas) {
                paginaActual = totalPaginas;
                actualizarPaginacion();
            }
        });
    }

    if (selectTamanoPagina) {
        selectTamanoPagina.addEventListener('change', function () {
            paginaActual = 1;
            actualizarPaginacion();
        });
    }

    // --------------------------------------------------------------------------
    // 8. Eventos de Filtros
    // --------------------------------------------------------------------------
    if (inputFiltro) {
        inputFiltro.addEventListener('input', () => aplicarFiltros(true));
    }
    if (selectFiltroPrioridad) {
        selectFiltroPrioridad.addEventListener('change', () => aplicarFiltros(true));
    }
    if (selectFiltroProveedor) {
        selectFiltroProveedor.addEventListener('change', () => aplicarFiltros(true));
    }
    if (selectFiltroItem) {
        selectFiltroItem.addEventListener('change', () => aplicarFiltros(true));
    }
    if (selectFiltroUom) {
        selectFiltroUom.addEventListener('change', () => aplicarFiltros(true));
    }
    if (selectFiltroFecha) {
        selectFiltroFecha.addEventListener('change', () => aplicarFiltros(true));
    }

    if (btnLimpiarFiltros) {
        btnLimpiarFiltros.addEventListener('click', function () {
            if (inputFiltro) inputFiltro.value = '';
            if (selectFiltroPrioridad) selectFiltroPrioridad.value = 'todos';
            if (selectFiltroProveedor) selectFiltroProveedor.value = '';
            if (selectFiltroItem) selectFiltroItem.value = '';
            if (selectFiltroUom) selectFiltroUom.value = '';
            if (selectFiltroFecha) selectFiltroFecha.value = '';
            aplicarFiltros(true);
        });
    }

    // --------------------------------------------------------------------------
    // 9. Carga y Selección de Lote
    // --------------------------------------------------------------------------
    window.cargarRegistro = function (idPrincipal, itemNum, prioridad) {
        if (!cajaId || !cajaItem) return;

        cajaId.value = idPrincipal || '';
        cajaItem.value = itemNum || '';

        // Habilitar botón de inspección
        if (btnInspeccionar) {
            btnInspeccionar.disabled = false;
        }

        // Mostrar chip de prioridad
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

        // Resaltado de fila activa en la tabla
        document.querySelectorAll('.fila-proceso').forEach(tr => tr.classList.remove('fila-activa'));
        const filaActual = document.getElementById(`fila-${idPrincipal}`);
        if (filaActual) {
            filaActual.classList.add('fila-activa');
        }

        if (textoEstado) {
            if (filaActual && filaActual.classList.contains('fila-iniciada')) {
                const cantEvaluadas = parseInt(filaActual.dataset.evaluadas || '0', 10);
                const sufijo = cantEvaluadas > 0 ? ` (${cantEvaluadas} característica(s) evaluada(s))` : '';
                textoEstado.innerHTML = `<strong style="color: #b45309">Lote #${idPrincipal} (${itemNum}) iniciado — Pendiente por terminar${sufijo}.</strong> Presione 'Iniciar Inspección Física' para continuar.`;
            } else {
                textoEstado.innerHTML = `<strong style="color: var(--nidec-green-dark)">Lote #${idPrincipal} (${itemNum}) seleccionado.</strong> Presione 'Iniciar Inspección Física'.`;
            }
        }
    };

    // --------------------------------------------------------------------------
    // 9.1 Marcado visual de inspecciones iniciadas (pendientes por terminar)
    // --------------------------------------------------------------------------
    function marcarInspeccionesIniciadas() {
        const filas = document.querySelectorAll('#tbody-proceso .fila-proceso');
        filas.forEach(fila => {
            const iniciada = fila.dataset.iniciada === '1';
            const evaluadas = parseInt(fila.dataset.evaluadas || '0', 10);

            if (iniciada || evaluadas > 0) {
                fila.classList.add('fila-iniciada');
                fila.title = `Inspección iniciada (${evaluadas} característica(s) evaluada(s)) • Pendiente por terminar — Clic para seleccionar • Doble clic para continuar`;

                const itemWrap = fila.querySelector('.col-item > div');
                if (itemWrap && !itemWrap.querySelector('.badge-inspeccion-iniciada')) {
                    const badge = document.createElement('span');
                    badge.className = 'badge-inspeccion-iniciada';
                    badge.title = `Inspección iniciada: ${evaluadas} característica(s) inspeccionada(s), pendiente por terminar`;
                    badge.textContent = '⏳ PENDIENTE POR TERMINAR';
                    itemWrap.appendChild(badge);
                }
            }
        });
    }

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

    window.iniciarInspeccionDirecta = function (id) {
        if (!id || !btnInspeccionar) return;
        const urlBase = btnInspeccionar.getAttribute('data-url-base') || '';
        if (urlBase) {
            const urlDestino = urlBase.replace('/0/', `/${id}/`);
            window.location.href = urlDestino;
        }
    };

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

    // --------------------------------------------------------------------------
    // 10. Inicialización
    // --------------------------------------------------------------------------
    marcarInspeccionesIniciadas();
    poblarDesplegablesDesdeTabla();
    aplicarFiltros(true);
});
