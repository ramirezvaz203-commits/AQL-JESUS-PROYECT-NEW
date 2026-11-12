/**
 * =============================================================================
 * CONTROL INTERACTIVO DE REPORTES, HISTORIAL Y TRAZABILIDAD - NIDEC AQL
 * Archivo: listado_registros.js
 * =============================================================================
 */

// Helper para obtener el token CSRF desde el DOM o cookies
function obtenerCsrfToken() {
    const inputCsrf = document.querySelector('[name=csrfmiddlewaretoken]');
    if (inputCsrf && inputCsrf.value) {
        return inputCsrf.value;
    }
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? match[1] : '';
}

// Configuración de endpoints (con valores de respaldo)
function getReportesUrls() {
    const config = window.REPORTES_CONFIG || {};
    return {
        urlModificarEstado: config.urlModificarEstado || '/reportes/api/modificar-estado/',
        urlImprimirEtiqueta: config.urlImprimirEtiqueta || '/reportes/api/imprimir-etiqueta/',
        urlModificarLote: config.urlModificarLote || '/reportes/api/modificar-lote/',
        urlDetallesInspeccion: config.urlDetallesInspeccion || '/reportes/api/detalles-inspeccion/'
    };
}

// Función para cambiar cantidad de registros por página
function cambiarRegistrosPorPagina(nuevoPerPage) {
    const form = document.getElementById('formFiltros');
    const inputPerPage = document.getElementById('inputHiddenPerPage');
    if (inputPerPage && form) {
        inputPerPage.value = nuevoPerPage;
        form.submit();
    }
}

// =============================================================================
// MODAL DE MODIFICACIÓN DE ESTADO / DICTAMEN
// =============================================================================
let estadoOriginal = '';

/**
 * Abre el modal y precarga la información del botón seleccionado
 */
function abrirModalModificacion(btn) {
    const modal = document.getElementById('modalModificacion');
    if (!modal) {
        mostrarToast('Acceso denegado: La modificación de dictámenes está restringida exclusivamente para el grupo de Gerentes y Supervisores.', 'error');
        return;
    }

    const modalIdRegistro = document.getElementById('modalIdRegistro');
    const modalSummaryId = document.getElementById('modalSummaryId');
    const modalSummaryLote = document.getElementById('modalSummaryLote');
    const modalSummaryParte = document.getElementById('modalSummaryParte');
    const modalSummaryProveedor = document.getElementById('modalSummaryProveedor');
    const modalSummaryInspector = document.getElementById('modalSummaryInspector');
    const modalSummaryEstadoBadge = document.getElementById('modalSummaryEstadoBadge');
    const modalNuevoEstado = document.getElementById('modalNuevoEstado');
    const modalNumDesviacion = document.getElementById('modalNumDesviacion');
    const modalNumOr = document.getElementById('modalNumOr');
    const modalNumScar = document.getElementById('modalNumScar');
    const modalMotivo = document.getElementById('modalMotivo');

    const id = btn.getAttribute('data-id');
    const lote = btn.getAttribute('data-lote');
    const parte = btn.getAttribute('data-parte');
    const proveedor = btn.getAttribute('data-proveedor');
    const inspector = btn.getAttribute('data-inspector');
    const estado = (btn.getAttribute('data-estado') || '').toUpperCase().trim();
    const desviacion = btn.getAttribute('data-desviacion');
    const or = btn.getAttribute('data-or');
    const scar = btn.getAttribute('data-scar');
    const motivoActual = btn.getAttribute('data-motivo') || '';

    estadoOriginal = estado;

    // Precargar datos
    if (modalIdRegistro) modalIdRegistro.value = id;
    if (modalSummaryId) modalSummaryId.innerText = `#${id}`;
    if (modalSummaryLote) modalSummaryLote.innerText = lote || '---';
    if (modalSummaryParte) modalSummaryParte.innerText = parte || '---';
    if (modalSummaryProveedor) modalSummaryProveedor.innerText = proveedor || '---';
    if (modalSummaryInspector) modalSummaryInspector.innerText = inspector || '---';

    // Generar badge de estado actual
    if (modalSummaryEstadoBadge && modalNuevoEstado) {
        if (estado === 'ACEPTADO' || estado === 'APROBADO') {
            modalSummaryEstadoBadge.innerHTML = '<span class="badge-status badge-aceptado">ACEPTADO</span>';
            modalNuevoEstado.value = 'RECHAZADO';
        } else {
            modalSummaryEstadoBadge.innerHTML = '<span class="badge-status badge-rechazado">RECHAZADO</span>';
            modalNuevoEstado.value = 'ACEPTADO';
        }
    }

    if (modalNumDesviacion) modalNumDesviacion.value = desviacion || '';
    if (modalNumOr) modalNumOr.value = or || '';
    if (modalNumScar) modalNumScar.value = scar || '';
    if (modalMotivo) modalMotivo.value = motivoActual || '';

    evaluarCambioEstado();

    // Mostrar modal
    modal.classList.add('active');
    if (modalMotivo) modalMotivo.focus();
}

/**
 * Cierra el modal de modificación
 */
function cerrarModal() {
    const modal = document.getElementById('modalModificacion');
    if (modal) {
        modal.classList.remove('active');
    }
}

/**
 * Ajusta avisos dinámicos según el estado seleccionado
 */
function evaluarCambioEstado() {
    const modalNuevoEstado = document.getElementById('modalNuevoEstado');
    const bannerDesviacion = document.getElementById('bannerDesviacionAviso');
    const bannerRechazo = document.getElementById('bannerRechazoAviso');

    if (!modalNuevoEstado || !bannerDesviacion || !bannerRechazo) return;

    const nuevo = modalNuevoEstado.value;
    if (nuevo === 'ACEPTADO' && estadoOriginal === 'RECHAZADO') {
        bannerDesviacion.style.display = 'flex';
        bannerRechazo.style.display = 'none';
    } else if (nuevo === 'RECHAZADO') {
        bannerDesviacion.style.display = 'none';
        bannerRechazo.style.display = 'flex';
    } else {
        bannerDesviacion.style.display = 'none';
        bannerRechazo.style.display = 'none';
    }
}

/**
 * Notificación Toast flotante
 */
function mostrarToast(mensaje, tipo = 'success') {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${tipo}`;
    toast.innerHTML = `
        <span>${tipo === 'success' ? '✅' : '⚠️'}</span>
        <div>${mensaje}</div>
    `;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 4500);
}

/**
 * Envía los cambios de modificación de dictamen al servidor vía AJAX
 * y actualiza dinámicamente la fila en la tabla manteniendo la simetría visual.
 */
function guardarModificacionEstado() {
    const modalIdRegistro = document.getElementById('modalIdRegistro');
    const modalNuevoEstado = document.getElementById('modalNuevoEstado');
    const modalNumDesviacion = document.getElementById('modalNumDesviacion');
    const modalNumOr = document.getElementById('modalNumOr');
    const modalNumScar = document.getElementById('modalNumScar');
    const modalMotivo = document.getElementById('modalMotivo');
    const modalAutorizadoPor = document.getElementById('modalAutorizadoPor');
    const btnGuardar = document.getElementById('btnGuardarModificacion');

    if (!modalIdRegistro || !modalNuevoEstado || !modalMotivo) return;

    const id = modalIdRegistro.value;
    const nuevoEstado = modalNuevoEstado.value;
    const desviacion = (modalNumDesviacion?.value || '').trim();
    const numOr = (modalNumOr?.value || '').trim();
    const numScar = (modalNumScar?.value || '').trim();
    const motivo = (modalMotivo?.value || '').trim();
    const autorizadoPor = (modalAutorizadoPor?.value || '').trim();

    if (!motivo) {
        alert('Por favor ingrese el motivo o justificación del cambio para fines de trazabilidad y auditoría.');
        modalMotivo.focus();
        return;
    }

    const csrfToken = obtenerCsrfToken();
    const formData = new FormData();
    formData.append('id_registro', id);
    formData.append('nuevo_estado', nuevoEstado);
    formData.append('num_desviacion', desviacion);
    formData.append('num_or', numOr);
    formData.append('num_scar', numScar);
    formData.append('motivo', motivo);
    formData.append('autorizado_por', autorizadoPor);

    if (btnGuardar) {
        btnGuardar.disabled = true;
        btnGuardar.innerHTML = '<span>⏳ Guardando...</span>';
    }

    const urls = getReportesUrls();

    fetch(urls.urlModificarEstado, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken
        },
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        if (btnGuardar) {
            btnGuardar.disabled = false;
            btnGuardar.innerHTML = `
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
                    <polyline points="17 21 17 13 7 13 7 21"></polyline>
                    <polyline points="7 3 7 8 15 8"></polyline>
                </svg>
                <span>Guardar Cambios</span>
            `;
        }

        if (data.status === 'success') {
            cerrarModal();
            mostrarToast(data.message, 'success');

            // Actualizar dinámicamente la fila en la tabla sin recargar toda la página
            const fila = document.getElementById(`fila-${id}`);
            if (fila) {
                const celdaEstado = fila.querySelector('.td-estado');
                const celdaDev = fila.querySelector('.td-desviacion');
                const celdaOr = fila.querySelector('.td-or');
                const celdaScar = fila.querySelector('.td-scar');
                const celdaDesc = fila.querySelector('.td-desc-mod');
                const btnMod = fila.querySelector('.btn-modificar-dictamen');
                const gridAcciones = fila.querySelector('.acciones-celda-grid');

                // Actualizar celda de estado y ranuras simétricas
                if (nuevoEstado === 'ACEPTADO') {
                    if (celdaEstado) {
                        celdaEstado.innerHTML = `
                            <span class="badge-status badge-aceptado">
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
                                    <polyline points="20 6 9 17 4 12"></polyline>
                                </svg>
                                ACEPTADO
                            </span>
                        `;
                    }

                    // Si se vuelve ACEPTADO, colocar botón de Imprimir en la columna 1
                    if (gridAcciones) {
                        const slotVacio = gridAcciones.querySelector('.slot-accion-vacio');
                        let btnPrintExistente = gridAcciones.querySelector('.btn-imprimir-etiqueta-reporte');
                        if (!btnPrintExistente) {
                            const btnPrint = document.createElement('button');
                            btnPrint.type = 'button';
                            btnPrint.className = 'btn-imprimir-etiqueta-reporte';
                            btnPrint.title = 'Imprimir etiquetas Zebra de liberación FIR-004';
                            btnPrint.setAttribute('data-id', data.registro.id_registro);
                            btnPrint.setAttribute('data-lote', data.registro.lote);
                            btnPrint.setAttribute('data-parte', data.registro.num_parte);
                            btnPrint.setAttribute('data-proveedor', btnMod?.getAttribute('data-proveedor') || 'N/A');
                            btnPrint.onclick = function() { abrirModalImpresion(this); };
                            btnPrint.innerHTML = `
                                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                                    <polyline points="6 9 6 2 18 2 18 9"></polyline>
                                    <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path>
                                    <rect x="6" y="14" width="12" height="8"></rect>
                                </svg>
                                Imprimir
                            `;
                            if (slotVacio) {
                                gridAcciones.replaceChild(btnPrint, slotVacio);
                            } else if (btnMod) {
                                gridAcciones.insertBefore(btnPrint, btnMod);
                            } else {
                                gridAcciones.appendChild(btnPrint);
                            }
                        }
                    }
                } else {
                    if (celdaEstado) {
                        celdaEstado.innerHTML = `
                            <span class="badge-status badge-rechazado">
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
                                    <line x1="18" y1="6" x2="6" y2="18"></line>
                                    <line x1="6" y1="6" x2="18" y2="18"></line>
                                </svg>
                                RECHAZADO
                            </span>
                        `;
                    }

                    // Si se cambia a RECHAZADO, reemplazar botón Imprimir por slot vacío simétrico
                    if (gridAcciones) {
                        let btnPrintExistente = gridAcciones.querySelector('.btn-imprimir-etiqueta-reporte');
                        if (btnPrintExistente) {
                            const slotVacio = document.createElement('div');
                            slotVacio.className = 'slot-accion-vacio';
                            slotVacio.setAttribute('aria-hidden', 'true');
                            gridAcciones.replaceChild(slotVacio, btnPrintExistente);
                        }
                    }
                }

                // Actualizar desviación
                if (celdaDev) {
                    if (desviacion) {
                        celdaDev.innerHTML = `<span class="badge-pill-dev">DEV #${desviacion}</span>`;
                    } else {
                        celdaDev.innerHTML = '<span style="color: #cbd5e1;">&mdash;</span>';
                    }
                }

                // Actualizar OR, SCAR
                if (celdaOr) celdaOr.innerText = numOr || '---';
                if (celdaScar) celdaScar.innerText = numScar || '---';

                // Actualizar descripción legible (sin 'Mod:')
                const descLimpia = (data.registro.descripcion || motivo || '').trim();
                if (celdaDesc) {
                    if (descLimpia) {
                        const btnExpandirHtml = descLimpia.length > 50
                            ? `<button type="button" class="btn-ver-comentario">Ver completo ▾</button>`
                            : '';
                        celdaDesc.innerHTML = `
                            <div class="comentario-wrap" title="Clic para expandir/contraer: ${descLimpia.replace(/"/g, '&quot;')}" onclick="toggleComentarioCompleto(this)">
                                <span class="comentario-texto">${descLimpia}</span>
                                ${btnExpandirHtml}
                                <span class="comentario-autor" title="Autorizado por ${autorizadoPor}">👤 ${autorizadoPor}</span>
                            </div>
                        `;
                    } else {
                        celdaDesc.innerHTML = '<span class="comentario-vacio">&mdash;</span>';
                    }
                }

                // Actualizar data attributes en el botón
                if (btnMod) {
                    btnMod.setAttribute('data-estado', nuevoEstado);
                    btnMod.setAttribute('data-desviacion', desviacion);
                    btnMod.setAttribute('data-or', numOr);
                    btnMod.setAttribute('data-scar', numScar);
                    btnMod.setAttribute('data-motivo', descLimpia);
                }

                // Resaltar la fila con animación visual
                fila.classList.remove('row-updated');
                void fila.offsetWidth; // Forzar reflow para reiniciar la animación
                fila.classList.add('row-updated');
            }
        } else {
            mostrarToast(data.message || 'Error al actualizar el estado.', 'error');
        }
    })
    .catch(err => {
        if (btnGuardar) {
            btnGuardar.disabled = false;
            btnGuardar.innerHTML = '<span>Guardar Cambios</span>';
        }
        console.error(err);
        mostrarToast('No se pudo guardar la información. Intente nuevamente.', 'error');
    });
}

// =============================================================================
// CONTROL DEL MODAL DE IMPRESIÓN ZEBRA ZPL (FIR-004)
// =============================================================================

/**
 * Abre el modal de impresión Zebra ZPL (FIR-004) precargando los datos
 * del lote aprobado desde los atributos data-* del botón pulsado.
 * @param {HTMLElement} btn - Botón disparador de la fila
 */
function abrirModalImpresion(btn) {
    const modalPrint = document.getElementById('modalImpresionZebra');
    const printIdRegistro = document.getElementById('printIdRegistro');
    const printLoteVal = document.getElementById('printLoteVal');
    const printSummaryLote = document.getElementById('printSummaryLote');
    const printSummaryParte = document.getElementById('printSummaryParte');
    const printSummaryProveedor = document.getElementById('printSummaryProveedor');
    const printSummaryId = document.getElementById('printSummaryId');
    const printCantidadInput = document.getElementById('printCantidadEtiquetas');
    const alertaPrint = document.getElementById('alertaImpresionReporte');

    if (!modalPrint) return;

    const id = btn.getAttribute('data-id');
    const lote = btn.getAttribute('data-lote');
    const parte = btn.getAttribute('data-parte');
    const proveedor = btn.getAttribute('data-proveedor');

    if (printIdRegistro) printIdRegistro.value = id || '';
    if (printLoteVal) printLoteVal.value = lote || '';
    if (printSummaryId) printSummaryId.innerText = `#${id}`;
    if (printSummaryLote) printSummaryLote.innerText = lote || '---';
    if (printSummaryParte) printSummaryParte.innerText = parte || '---';
    if (printSummaryProveedor) printSummaryProveedor.innerText = proveedor || '---';
    if (printCantidadInput) printCantidadInput.value = 1;

    if (alertaPrint) {
        alertaPrint.className = 'alerta-impresion-reporte';
        alertaPrint.style.display = 'none';
        alertaPrint.textContent = '';
    }

    modalPrint.classList.add('active');
}

/**
 * Cierra el modal de impresión Zebra ZPL.
 */
function cerrarModalImpresion() {
    const modalPrint = document.getElementById('modalImpresionZebra');
    if (modalPrint) {
        modalPrint.classList.remove('active');
    }
}

/**
 * Ejecuta la petición AJAX al servidor para enviar el comando ZPL II
 * de impresión de etiquetas FIR-004 a la impresora Zebra en red.
 */
function ejecutarImpresionReporte() {
    const printLoteVal = document.getElementById('printLoteVal');
    const printCantidadInput = document.getElementById('printCantidadEtiquetas');
    const btnEjecutarPrint = document.getElementById('btnEjecutarImpresionReporte');
    const alertaPrint = document.getElementById('alertaImpresionReporte');

    const lote = (printLoteVal?.value || '').trim();
    const cantidad = parseInt(printCantidadInput?.value, 10) || 1;
    const csrfToken = obtenerCsrfToken();

    if (!lote) {
        alert("No se encontró el número de lote para imprimir.");
        return;
    }

    let textoOriginal = '';
    if (btnEjecutarPrint) {
        btnEjecutarPrint.disabled = true;
        textoOriginal = btnEjecutarPrint.innerHTML;
        btnEjecutarPrint.innerHTML = '<span>⏳ Enviando a impresión...</span>';
    }

    if (alertaPrint) {
        alertaPrint.style.display = 'none';
        alertaPrint.textContent = '';
    }

    const fd = new FormData();
    fd.append('lote', lote);
    fd.append('cantidad', cantidad);

    const urls = getReportesUrls();

    fetch(urls.urlImprimirEtiqueta, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: fd
    })
    .then(res => res.json())
    .then(data => {
        if (btnEjecutarPrint) {
            btnEjecutarPrint.disabled = false;
            btnEjecutarPrint.innerHTML = textoOriginal;
        }

        if (alertaPrint) {
            alertaPrint.style.display = 'block';
            if (data.status === 'success') {
                alertaPrint.className = 'alerta-impresion-reporte exito';
                alertaPrint.textContent = `✔ ${data.message}`;
                mostrarToast(data.message, 'success');
            } else {
                alertaPrint.className = 'alerta-impresion-reporte error';
                alertaPrint.textContent = `✖ ${data.message}`;
                mostrarToast(data.message || 'Error de impresión', 'error');
            }
        }
    })
    .catch(err => {
        if (btnEjecutarPrint) {
            btnEjecutarPrint.disabled = false;
            btnEjecutarPrint.innerHTML = textoOriginal;
        }
        if (alertaPrint) {
            alertaPrint.style.display = 'block';
            alertaPrint.className = 'alerta-impresion-reporte error';
            alertaPrint.textContent = '✖ Error de comunicación con la impresora de etiquetas.';
        }
        mostrarToast('Error de conexión con la impresora de etiquetas.', 'error');
    });
}

// =============================================================================
// EDICIÓN RÁPIDA DE NÚMERO DE LOTE EN COLUMNA CON CONFIRMACIÓN
// =============================================================================
let inputLotePendiente = null;

/**
 * Detecta cuando el usuario escribe un valor distinto al lote original
 * para resaltar el campo y el botón de guardado rápido.
 */
function verificarCambioLoteInline(input) {
    if (!input) return;
    const wrap = input.closest('.lote-inline-wrap');
    if (!wrap) return;
    const original = (input.getAttribute('data-original') || '').trim();
    const actual = (input.value || '').trim();
    if (actual && actual !== original) {
        wrap.classList.add('modificado');
    } else {
        wrap.classList.remove('modificado');
    }
}

/**
 * Permite confirmar con Enter o revertir con Escape dentro del input de lote.
 */
function manejarTeclaLoteInline(event, input) {
    if (event.key === 'Enter') {
        event.preventDefault();
        solicitarConfirmacionLoteInline(input);
    } else if (event.key === 'Escape') {
        event.preventDefault();
        const original = input.getAttribute('data-original') || '';
        input.value = original;
        verificarCambioLoteInline(input);
        input.blur();
    }
}

/**
 * Disparador desde el botón de check junto al input de lote.
 */
function solicitarConfirmacionLoteBoton(btn) {
    const wrap = btn.closest('.lote-inline-wrap');
    if (!wrap) return;
    const input = wrap.querySelector('.input-lote-inline');
    if (!input) return;

    const original = (input.getAttribute('data-original') || '').trim();
    const nuevo = (input.value || '').trim();

    if (nuevo === original) {
        input.focus();
        input.select();
        return;
    }
    solicitarConfirmacionLoteInline(input);
}

/**
 * Valida el nuevo lote y abre el modal de confirmación antes de guardar.
 */
function solicitarConfirmacionLoteInline(input) {
    const modalConfirmLote = document.getElementById('modalConfirmarLote');
    const confirmLoteId = document.getElementById('confirmLoteId');
    const confirmLoteParte = document.getElementById('confirmLoteParte');
    const confirmLoteAnterior = document.getElementById('confirmLoteAnterior');
    const confirmLoteNuevo = document.getElementById('confirmLoteNuevo');
    const btnConfirmarCambioLote = document.getElementById('btnConfirmarCambioLote');

    if (!input) return;
    if (!modalConfirmLote) {
        mostrarToast('Acceso denegado: La modificación de lotes está restringida exclusivamente para el grupo de Gerentes y Supervisores.', 'error');
        const orig = (input.getAttribute('data-original') || '').trim();
        input.value = orig;
        verificarCambioLoteInline(input);
        return;
    }
    if (modalConfirmLote.classList.contains('active')) {
        return;
    }

    const original = (input.getAttribute('data-original') || '').trim();
    const nuevo = (input.value || '').trim();

    if (!nuevo) {
        mostrarToast('El número de lote no puede quedar vacío.', 'error');
        input.value = original;
        verificarCambioLoteInline(input);
        return;
    }

    if (nuevo === original) {
        input.value = original;
        verificarCambioLoteInline(input);
        return;
    }

    inputLotePendiente = input;
    const id = input.getAttribute('data-id') || '';
    const parte = input.getAttribute('data-parte') || '---';

    if (confirmLoteId) confirmLoteId.innerText = `#${id}`;
    if (confirmLoteParte) confirmLoteParte.innerText = parte;
    if (confirmLoteAnterior) confirmLoteAnterior.innerText = original || '---';
    if (confirmLoteNuevo) confirmLoteNuevo.innerText = nuevo;

    if (modalConfirmLote) {
        modalConfirmLote.classList.add('active');
    }
    if (btnConfirmarCambioLote) {
        btnConfirmarCambioLote.focus();
    }
}

/**
 * Cancela el cambio de lote, cierra el modal y restaura el valor original en el input.
 */
function cancelarCambioLoteInline() {
    const modalConfirmLote = document.getElementById('modalConfirmarLote');
    if (inputLotePendiente) {
        const original = inputLotePendiente.getAttribute('data-original') || '';
        inputLotePendiente.value = original;
        verificarCambioLoteInline(inputLotePendiente);
        inputLotePendiente = null;
    }
    if (modalConfirmLote) {
        modalConfirmLote.classList.remove('active');
    }
}

/**
 * Envía la solicitud AJAX para actualizar únicamente el número de lote tras la confirmación.
 */
function ejecutarCambioLoteInline() {
    if (!inputLotePendiente) return;

    const modalConfirmLote = document.getElementById('modalConfirmarLote');
    const btnConfirmarCambioLote = document.getElementById('btnConfirmarCambioLote');

    const input = inputLotePendiente;
    const id = input.getAttribute('data-id');
    const original = (input.getAttribute('data-original') || '').trim();
    const nuevoLote = (input.value || '').trim();
    const csrfToken = obtenerCsrfToken();

    const fd = new FormData();
    fd.append('id_registro', id);
    fd.append('nuevo_lote', nuevoLote);

    let textoBtnOriginal = '';
    if (btnConfirmarCambioLote) {
        btnConfirmarCambioLote.disabled = true;
        textoBtnOriginal = btnConfirmarCambioLote.innerHTML;
        btnConfirmarCambioLote.innerHTML = '<span>⏳ Guardando...</span>';
    }

    const urls = getReportesUrls();

    fetch(urls.urlModificarLote, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: fd
    })
    .then(res => res.json())
    .then(data => {
        if (btnConfirmarCambioLote) {
            btnConfirmarCambioLote.disabled = false;
            btnConfirmarCambioLote.innerHTML = textoBtnOriginal;
        }

        if (data.status === 'success') {
            const loteGuardado = data.registro?.lote || nuevoLote;
            input.value = loteGuardado;
            input.setAttribute('data-original', loteGuardado);
            verificarCambioLoteInline(input);

            // Sincronizar data-lote en botones de la misma fila (Imprimir y Modificar)
            const fila = document.getElementById(`fila-${id}`);
            if (fila) {
                const btnPrint = fila.querySelector('.btn-imprimir-etiqueta-reporte');
                if (btnPrint) btnPrint.setAttribute('data-lote', loteGuardado);

                const btnMod = fila.querySelector('.btn-modificar-dictamen');
                if (btnMod) btnMod.setAttribute('data-lote', loteGuardado);

                fila.classList.remove('row-updated');
                void fila.offsetWidth;
                fila.classList.add('row-updated');
            }

            inputLotePendiente = null;
            if (modalConfirmLote) modalConfirmLote.classList.remove('active');
            mostrarToast(data.message, 'success');
        } else {
            input.value = original;
            verificarCambioLoteInline(input);
            inputLotePendiente = null;
            if (modalConfirmLote) modalConfirmLote.classList.remove('active');
            mostrarToast(data.message || 'Error al actualizar el número de lote.', 'error');
        }
    })
    .catch(err => {
        if (btnConfirmarCambioLote) {
            btnConfirmarCambioLote.disabled = false;
            btnConfirmarCambioLote.innerHTML = textoBtnOriginal;
        }
        console.error(err);
        input.value = original;
        verificarCambioLoteInline(input);
        inputLotePendiente = null;
        if (modalConfirmLote) modalConfirmLote.classList.remove('active');
        mostrarToast('No se pudo actualizar el número de lote. Intente nuevamente.', 'error');
    });
}

// =============================================================================
// EXPANSIÓN / CONTRACCIÓN DE COMENTARIOS COMPLETOS
// =============================================================================
function toggleComentarioCompleto(contenedor) {
    if (!contenedor) return;
    const expandido = contenedor.classList.toggle('expandido');
    const btn = contenedor.querySelector('.btn-ver-comentario');
    if (btn) {
        btn.textContent = expandido ? 'Contraer ▴' : 'Ver completo ▾';
    }
}

// =============================================================================
// SELECCIÓN DE FILA Y DETALLES DE CARACTERÍSTICAS INSPECCIONADAS
// =============================================================================
let registroSeleccionado = null;

function crearCeldaDetalle(valor, extraClass) {
    const td = document.createElement('td');
    if (extraClass) td.className = extraClass;
    if (valor === null || valor === undefined || valor === '') {
        const spanVacio = document.createElement('span');
        spanVacio.className = 'detalle-valor-vacio';
        spanVacio.textContent = '—';
        td.appendChild(spanVacio);
    } else {
        td.textContent = String(valor);
    }
    return td;
}

function crearCeldaEstadoDetalle(valor) {
    const td = document.createElement('td');
    const texto = (valor || '').trim();
    if (!texto) {
        const spanVacio = document.createElement('span');
        spanVacio.className = 'detalle-valor-vacio';
        spanVacio.textContent = '—';
        td.appendChild(spanVacio);
        return td;
    }

    const upper = texto.toUpperCase();
    const badge = document.createElement('span');
    if (upper === 'ACEPTADO' || upper === 'APROBADO' || upper === 'BUENO') {
        badge.className = 'badge-status badge-aceptado';
    } else if (upper === 'RECHAZADO' || upper === 'MALO') {
        badge.className = 'badge-status badge-rechazado';
    } else {
        badge.className = 'badge-status badge-desconocido';
    }
    badge.textContent = texto;
    td.appendChild(badge);
    return td;
}

function seleccionarFilaReporte(fila) {
    if (!fila) return;
    const id = fila.getAttribute('data-id');
    if (!id) return;

    document.querySelectorAll('#tablaRegistros tbody tr.fila-seleccionada').forEach(tr => {
        tr.classList.remove('fila-seleccionada');
    });
    fila.classList.add('fila-seleccionada');

    const inputLote = fila.querySelector('.input-lote-inline');
    const loteActual = inputLote ? inputLote.value.trim() : (fila.getAttribute('data-lote') || '---');

    registroSeleccionado = {
        id: id,
        lote: loteActual || '---',
        parte: fila.getAttribute('data-parte') || '---',
        estado: fila.getAttribute('data-estado') || ''
    };

    const barra = document.getElementById('barraSeleccionDetalles');
    const badgeId = document.getElementById('seleccionBadgeId');
    const metaLote = document.getElementById('seleccionMetaLote');
    const metaParte = document.getElementById('seleccionMetaParte');

    if (badgeId) badgeId.textContent = `#${registroSeleccionado.id}`;
    if (metaLote) metaLote.textContent = registroSeleccionado.lote;
    if (metaParte) metaParte.textContent = registroSeleccionado.parte;
    if (barra) barra.style.display = 'flex';
}

function limpiarSeleccionFila() {
    registroSeleccionado = null;
    document.querySelectorAll('#tablaRegistros tbody tr.fila-seleccionada').forEach(tr => {
        tr.classList.remove('fila-seleccionada');
    });
    const barra = document.getElementById('barraSeleccionDetalles');
    if (barra) barra.style.display = 'none';
}

function cerrarDetallesInspeccion() {
    const seccion = document.getElementById('seccionDetallesInspeccion');
    if (seccion) seccion.style.display = 'none';
}

function renderizarTablaDetalles(data) {
    const seccion = document.getElementById('seccionDetallesInspeccion');
    const tbody = document.getElementById('tbodyDetallesInspeccion');
    const badgeReg = document.getElementById('badgeDetallesRegistro');
    const badgeTotal = document.getElementById('badgeTotalDetalles');
    const metaResumen = document.getElementById('detallesMetaResumen');

    if (!seccion || !tbody) return;

    const reg = data.registro || {};
    const detalles = Array.isArray(data.detalles) ? data.detalles : [];

    if (badgeReg) badgeReg.textContent = `Registro #${reg.id_registro || '---'}`;
    if (badgeTotal) {
        badgeTotal.textContent = `${detalles.length} ${detalles.length === 1 ? 'característica' : 'características'}`;
    }
    if (metaResumen) {
        metaResumen.textContent = `Lote: ${reg.lote || '---'} • Parte: ${reg.num_parte || '---'}`;
    }

    tbody.innerHTML = '';

    if (detalles.length === 0) {
        const trVacio = document.createElement('tr');
        const tdVacio = document.createElement('td');
        tdVacio.colSpan = 15;
        tdVacio.className = 'td-empty-state';
        tdVacio.textContent = 'No hay características inspeccionadas registradas para este registro.';
        trVacio.appendChild(tdVacio);
        tbody.appendChild(trVacio);
    } else {
        detalles.forEach(item => {
            const tr = document.createElement('tr');
            tr.appendChild(crearCeldaDetalle(item.id_inspeccion, 'td-id'));
            tr.appendChild(crearCeldaDetalle(item.id_registro, 'td-id'));
            tr.appendChild(crearCeldaDetalle(item.lote, 'td-lote-detalle'));
            tr.appendChild(crearCeldaDetalle(item.num_parte, 'td-parte'));
            tr.appendChild(crearCeldaDetalle(item.componente, 'td-centrada'));
            tr.appendChild(crearCeldaDetalle(item.caracteristica));
            tr.appendChild(crearCeldaDetalle(item.lectura, 'td-numerica'));
            tr.appendChild(crearCeldaDetalle(item.intervaloini, 'td-numerica'));
            tr.appendChild(crearCeldaDetalle(item.intervalofin, 'td-numerica'));
            tr.appendChild(crearCeldaDetalle(item.met_inspeccion));
            tr.appendChild(crearCeldaEstadoDetalle(item.estado));
            tr.appendChild(crearCeldaDetalle(item.fecha_registro));
            tr.appendChild(crearCeldaDetalle(item.inspector));
            tr.appendChild(crearCeldaEstadoDetalle(item.estado_registro));
            tr.appendChild(crearCeldaDetalle(item.descripcion));
            tbody.appendChild(tr);
        });
    }

    seccion.style.display = 'block';
    seccion.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function cargarDetallesInspeccion() {
    if (!registroSeleccionado || !registroSeleccionado.id) {
        mostrarToast('Seleccione primero una fila de la tabla de reportes.', 'error');
        return;
    }

    const btn = document.getElementById('btnVerDetallesRegistro');
    const spanTexto = btn ? btn.querySelector('span') : null;
    if (btn) btn.disabled = true;
    if (spanTexto) spanTexto.textContent = 'Cargando...';

    const { urlDetallesInspeccion } = getReportesUrls();
    const url = `${urlDetallesInspeccion}?id_registro=${encodeURIComponent(registroSeleccionado.id)}`;

    fetch(url, {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(res => res.json().then(data => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
        if (!ok || data.status !== 'success') {
            mostrarToast((data && data.message) || 'No se pudieron cargar los detalles de inspección.', 'error');
            return;
        }
        renderizarTablaDetalles(data);
    })
    .catch(err => {
        console.error(err);
        mostrarToast('Error de conexión al consultar las características inspeccionadas.', 'error');
    })
    .finally(() => {
        if (btn) btn.disabled = false;
        if (spanTexto) spanTexto.textContent = 'Ver detalles';
    });
}

// =============================================================================
// INICIALIZACIÓN Y EVENT LISTENERS GLOBALES
// =============================================================================
document.addEventListener('DOMContentLoaded', function () {
    const tbodyRegistros = document.querySelector('#tablaRegistros tbody');
    if (tbodyRegistros) {
        tbodyRegistros.addEventListener('click', function (e) {
            if (e.target.closest('input, button, a, select, textarea, .comentario-wrap, .lote-inline-wrap')) {
                return;
            }
            const fila = e.target.closest('tr.fila-reporte');
            if (fila) {
                seleccionarFilaReporte(fila);
            }
        });
    }
    const modal = document.getElementById('modalModificacion');
    const modalPrint = document.getElementById('modalImpresionZebra');
    const modalConfirmLote = document.getElementById('modalConfirmarLote');

    // Botones stepper para modal de impresión
    const btnRestarPrint = document.getElementById('btnRestarEtiquetaReporte');
    const btnSumarPrint = document.getElementById('btnSumarEtiquetaReporte');
    const printCantidadInput = document.getElementById('printCantidadEtiquetas');

    if (btnRestarPrint && printCantidadInput) {
        btnRestarPrint.onclick = function () {
            let v = parseInt(printCantidadInput.value, 10) || 1;
            if (v > 1) printCantidadInput.value = v - 1;
        };
    }

    if (btnSumarPrint && printCantidadInput) {
        btnSumarPrint.onclick = function () {
            let v = parseInt(printCantidadInput.value, 10) || 1;
            if (v < 99) printCantidadInput.value = v + 1;
        };
    }

    // Cerrar modal al hacer clic en el backdrop/overlay
    if (modal) {
        modal.addEventListener('click', function (e) {
            if (e.target === modal) cerrarModal();
        });
    }

    if (modalPrint) {
        modalPrint.addEventListener('click', function (e) {
            if (e.target === modalPrint) cerrarModalImpresion();
        });
    }

    if (modalConfirmLote) {
        modalConfirmLote.addEventListener('click', function (e) {
            if (e.target === modalConfirmLote) cancelarCambioLoteInline();
        });
    }

    // Tecla Escape para cerrar cualquiera de los modales abiertos
    window.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            if (modal && modal.classList.contains('active')) cerrarModal();
            if (modalPrint && modalPrint.classList.contains('active')) cerrarModalImpresion();
            if (modalConfirmLote && modalConfirmLote.classList.contains('active')) cancelarCambioLoteInline();
        }
    });

    // Envío fluido al presionar Enter en campos de búsqueda y filtros (Lote, Packing Slip, BOL, etc.)
    const formFiltros = document.getElementById('formFiltros');
    if (formFiltros) {
        formFiltros.querySelectorAll('input').forEach(input => {
            input.addEventListener('keydown', function (e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    formFiltros.submit();
                }
            });
        });
    }

    // Detectar comentarios desbordados para añadir el botón 'Ver completo'
    document.querySelectorAll('.comentario-wrap').forEach(wrap => {
        const textoEl = wrap.querySelector('.comentario-texto');
        if (textoEl && textoEl.scrollHeight > textoEl.clientHeight + 2) {
            if (!wrap.querySelector('.btn-ver-comentario')) {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'btn-ver-comentario';
                btn.textContent = 'Ver completo ▾';
                textoEl.insertAdjacentElement('afterend', btn);
            }
        }
    });
});

