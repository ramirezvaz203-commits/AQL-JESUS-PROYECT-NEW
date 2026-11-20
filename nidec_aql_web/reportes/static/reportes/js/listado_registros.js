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
        urlDetallesCaracteristicas: config.urlDetallesCaracteristicas || '/reportes/api/detalles-caracteristicas/',
        urlExportarDetallesExcel: config.urlExportarDetallesExcel || '/reportes/exportar-detalles-excel/',
        urlFolioFir001: config.urlFolioFir001 || '/reportes/api/fir001/folio/',
        urlGenerarExcelFir001: config.urlGenerarExcelFir001 || '/reportes/api/fir001/generar-excel/',
        urlEnviarCorreoFir001: config.urlEnviarCorreoFir001 || '/reportes/api/fir001/enviar-correo/',
        urlCalcularHorasHombreFir001: config.urlCalcularHorasHombreFir001 || '/reportes/api/fir001/calcular-horas-hombre/'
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
                const descLimpia = (data.registro.descripcion || motivo || '').trim();
                fila.setAttribute('data-estado', nuevoEstado);

                // Actualizar celda de estado y Ranura 1 (izquierda de Modificar)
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

                    // Si se vuelve ACEPTADO, colocar botón Imprimir en Ranura 1 (izquierda de Modificar)
                    if (gridAcciones) {
                        const slotReemplazo = gridAcciones.querySelector('.btn-fir001-reporte') || gridAcciones.querySelector('.slot-accion-vacio');
                        let btnPrintExistente = gridAcciones.querySelector('.btn-imprimir-etiqueta-reporte');
                        if (!btnPrintExistente) {
                            const btnPrint = document.createElement('button');
                            btnPrint.type = 'button';
                            btnPrint.className = 'btn-imprimir-etiqueta-reporte';
                            btnPrint.title = 'Imprimir etiquetas Zebra de liberación FIR-004';
                            btnPrint.setAttribute('data-id', data.registro.id_registro);
                            btnPrint.setAttribute('data-lote', data.registro.lote);
                            btnPrint.setAttribute('data-parte', data.registro.num_parte);
                            btnPrint.setAttribute('data-proveedor', btnMod?.getAttribute('data-proveedor') || fila.getAttribute('data-proveedor') || 'N/A');
                            btnPrint.onclick = function() { abrirModalImpresion(this); };
                            btnPrint.innerHTML = `
                                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                                    <polyline points="6 9 6 2 18 2 18 9"></polyline>
                                    <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path>
                                    <rect x="6" y="14" width="12" height="8"></rect>
                                </svg>
                                Imprimir
                            `;
                            if (slotReemplazo) {
                                gridAcciones.replaceChild(btnPrint, slotReemplazo);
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

                    // Si se cambia a RECHAZADO, colocar botón FIR-001 en Ranura 1 (izquierda de Modificar)
                    if (gridAcciones) {
                        const slotReemplazo = gridAcciones.querySelector('.btn-imprimir-etiqueta-reporte') || gridAcciones.querySelector('.slot-accion-vacio');
                        let btnFirExistente = gridAcciones.querySelector('.btn-fir001-reporte');
                        if (!btnFirExistente) {
                            const btnFir = document.createElement('button');
                            btnFir.type = 'button';
                            btnFir.className = 'btn-fir001-reporte';
                            btnFir.title = 'Llenar formato FIR-001 (Rechazado No Usar), generar Excel y enviar a departamentos';
                            btnFir.setAttribute('data-id', data.registro.id_registro);
                            btnFir.setAttribute('data-parte', data.registro.num_parte || fila.getAttribute('data-parte') || '');
                            btnFir.setAttribute('data-descripcion', fila.getAttribute('data-descripcion') || '');
                            btnFir.setAttribute('data-fecha', fila.getAttribute('data-fecha') || '');
                            btnFir.setAttribute('data-inspector', btnMod?.getAttribute('data-inspector') || fila.getAttribute('data-inspector') || '');
                            btnFir.setAttribute('data-cantidad', fila.getAttribute('data-cantidad') || '');
                            btnFir.setAttribute('data-proveedor', btnMod?.getAttribute('data-proveedor') || fila.getAttribute('data-proveedor') || '');
                            btnFir.setAttribute('data-lote', data.registro.lote || fila.getAttribute('data-lote') || '');
                            btnFir.setAttribute('data-defecto', descLimpia);
                            btnFir.setAttribute('data-muestra', fila.getAttribute('data-muestra') || '');
                            btnFir.setAttribute('data-sir', numScar || '');
                            btnFir.setAttribute('data-dev', desviacion || '');
                            btnFir.setAttribute('data-folio', numOr || String(data.registro.id_registro));
                            btnFir.onclick = function() { abrirModalFir001(this); };
                            btnFir.innerHTML = `
                                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
                                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                                    <polyline points="14 2 14 8 20 8"></polyline>
                                    <line x1="8" y1="13" x2="16" y2="13"></line>
                                    <line x1="8" y1="17" x2="16" y2="17"></line>
                                </svg>
                                FIR-001
                            `;
                            if (slotReemplazo) {
                                gridAcciones.replaceChild(btnFir, slotReemplazo);
                            } else if (btnMod) {
                                gridAcciones.insertBefore(btnFir, btnMod);
                            } else {
                                gridAcciones.appendChild(btnFir);
                            }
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

                const btnFir = fila.querySelector('.btn-fir001-reporte');
                if (btnFir) {
                    if (desviacion) btnFir.setAttribute('data-dev', desviacion);
                    if (numScar) btnFir.setAttribute('data-sir', numScar);
                    if (numOr) btnFir.setAttribute('data-folio', numOr);
                    if (descLimpia) btnFir.setAttribute('data-defecto', descLimpia);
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

                const btnFir = fila.querySelector('.btn-fir001-reporte');
                if (btnFir) btnFir.setAttribute('data-lote', loteGuardado);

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
// INICIALIZACIÓN Y EVENT LISTENERS GLOBALES
// =============================================================================
document.addEventListener('DOMContentLoaded', function () {
    const modal = document.getElementById('modalModificacion');
    const modalPrint = document.getElementById('modalImpresionZebra');
    const modalConfirmLote = document.getElementById('modalConfirmarLote');
    const modalFir001 = document.getElementById('modalFir001');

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

    if (modalFir001) {
        modalFir001.addEventListener('click', function (e) {
            if (e.target === modalFir001) cerrarModalFir001();
        });
    }

    // Tecla Escape para cerrar cualquiera de los modales abiertos
    window.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            if (modal && modal.classList.contains('active')) cerrarModal();
            if (modalPrint && modalPrint.classList.contains('active')) cerrarModalImpresion();
            if (modalConfirmLote && modalConfirmLote.classList.contains('active')) cancelarCambioLoteInline();
            if (modalFir001 && modalFir001.classList.contains('active')) cerrarModalFir001();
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

    // Selección de fila en la tabla de reportes para habilitar "Ver detalles" en la tarjeta de filtros
    const tbodyReportes = document.querySelector('#tablaRegistros tbody');
    if (tbodyReportes) {
        tbodyReportes.addEventListener('click', function (e) {
            if (e.target.closest('input, button, a, select, textarea, label, .comentario-wrap, .lote-inline-wrap, .acciones-celda-grid')) {
                return;
            }
            const fila = e.target.closest('tr.fila-reporte');
            if (!fila) return;
            seleccionarFilaReporte(fila);
        });
    }

    // Recargar detalles al cambiar cualquiera de los 3 filtros (num_parte, mes, año)
    ['detalleFiltroParte', 'detalleFiltroMes', 'detalleFiltroAnio'].forEach(idEl => {
        const el = document.getElementById(idEl);
        if (el) {
            el.addEventListener('change', function () {
                cargarDetallesCaracteristicas(1);
            });
        }
    });
});


// =============================================================================
// VISTA DE DETALLES DE CARACTERÍSTICAS INSPECCIONADAS POR NÚMERO DE PARTE
// =============================================================================
let registroSeleccionado = null;
let paginaDetallesActual = 1;

function escapeHtmlReporte(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function seleccionarFilaReporte(fila) {
    if (!fila) return;

    document.querySelectorAll('#tablaRegistros tbody tr.fila-reporte.fila-seleccionada').forEach(tr => {
        tr.classList.remove('fila-seleccionada');
    });
    fila.classList.add('fila-seleccionada');

    const id = fila.getAttribute('data-id') || '';
    const lote = fila.getAttribute('data-lote') || '---';
    const numParte = fila.getAttribute('data-parte') || '';
    const proveedor = fila.getAttribute('data-proveedor') || 'N/A';
    const estado = fila.getAttribute('data-estado') || '';

    registroSeleccionado = { id, lote, numParte, proveedor, estado };

    const contenedorBtn = document.getElementById('contenedorBotonVerDetalles');
    const badge = document.getElementById('seleccionRegistroBadge');
    if (badge) {
        badge.textContent = `#${id} · Lote ${lote} · ${numParte || 'Sin Parte'}`;
    }
    if (contenedorBtn) {
        contenedorBtn.style.display = 'inline-flex';
    }
}

function limpiarSeleccionFila() {
    registroSeleccionado = null;
    document.querySelectorAll('#tablaRegistros tbody tr.fila-reporte.fila-seleccionada').forEach(tr => {
        tr.classList.remove('fila-seleccionada');
    });
    const contenedorBtn = document.getElementById('contenedorBotonVerDetalles');
    if (contenedorBtn) {
        contenedorBtn.style.display = 'none';
    }
}

function _asegurarOpcionSelect(selectEl, valor, textoDefault) {
    if (!selectEl) return;
    if (!valor) return;
    const existe = Array.from(selectEl.options).some(opt => opt.value === valor);
    if (!existe) {
        const opt = document.createElement('option');
        opt.value = valor;
        opt.textContent = textoDefault || valor;
        selectEl.appendChild(opt);
    }
}

function abrirVistaDetallesCaracteristicas() {
    if (!registroSeleccionado || !registroSeleccionado.numParte) {
        mostrarToast('Seleccione una fila de la tabla para ver los detalles de sus características.', 'error');
        return;
    }

    const vistaPrincipal = document.getElementById('vistaFiltrosPrincipal');
    const vistaDetalles = document.getElementById('vistaFiltrosDetalles');
    const secTablaReg = document.getElementById('seccionTablaRegistros');
    const secTablaDet = document.getElementById('seccionTablaDetalles');

    const selParte = document.getElementById('detalleFiltroParte');
    const selMes = document.getElementById('detalleFiltroMes');
    const selAnio = document.getElementById('detalleFiltroAnio');

    if (selParte) {
        _asegurarOpcionSelect(selParte, registroSeleccionado.numParte);
        selParte.value = registroSeleccionado.numParte;
    }
    if (selMes) selMes.value = '';
    if (selAnio) selAnio.value = '';

    if (vistaPrincipal) vistaPrincipal.style.display = 'none';
    if (vistaDetalles) vistaDetalles.style.display = 'block';
    if (secTablaReg) secTablaReg.style.display = 'none';
    if (secTablaDet) secTablaDet.style.display = 'block';

    cargarDetallesCaracteristicas(1);
}

function volverAListaReportes() {
    const vistaPrincipal = document.getElementById('vistaFiltrosPrincipal');
    const vistaDetalles = document.getElementById('vistaFiltrosDetalles');
    const secTablaReg = document.getElementById('seccionTablaRegistros');
    const secTablaDet = document.getElementById('seccionTablaDetalles');

    if (vistaDetalles) vistaDetalles.style.display = 'none';
    if (vistaPrincipal) vistaPrincipal.style.display = 'block';
    if (secTablaDet) secTablaDet.style.display = 'none';
    if (secTablaReg) secTablaReg.style.display = 'block';
}

function limpiarFiltrosDetalles() {
    const selMes = document.getElementById('detalleFiltroMes');
    const selAnio = document.getElementById('detalleFiltroAnio');
    if (selMes) selMes.value = '';
    if (selAnio) selAnio.value = '';
    cargarDetallesCaracteristicas(1);
}

function _actualizarSelectOpciones(selectEl, valores, etiquetaVacia, valorActual) {
    if (!selectEl) return;
    const prev = valorActual !== undefined ? String(valorActual) : selectEl.value;
    selectEl.innerHTML = '';

    const optVacia = document.createElement('option');
    optVacia.value = '';
    optVacia.textContent = etiquetaVacia;
    selectEl.appendChild(optVacia);

    (valores || []).forEach(v => {
        const valStr = String(v);
        const opt = document.createElement('option');
        opt.value = valStr;
        opt.textContent = valStr;
        selectEl.appendChild(opt);
    });

    if (prev && Array.from(selectEl.options).some(o => o.value === prev)) {
        selectEl.value = prev;
    }
}

function _renderEstadoBadgeDetalle(valor) {
    const upper = (valor || '').trim().toUpperCase();
    if (!upper) return '<span style="color: #94a3b8;">&mdash;</span>';
    if (upper === 'ACEPTADO' || upper === 'APROBADO' || upper === 'BUENO') {
        return `<span class="badge-status badge-aceptado">${escapeHtmlReporte(valor)}</span>`;
    }
    if (upper === 'RECHAZADO' || upper === 'MALO') {
        return `<span class="badge-status badge-rechazado">${escapeHtmlReporte(valor)}</span>`;
    }
    return `<span class="badge-status badge-desconocido">${escapeHtmlReporte(valor)}</span>`;
}

function _renderPaginacionDetalles(data) {
    const infoEl = document.getElementById('detallesPaginationInfo');
    const linksEl = document.getElementById('detallesPaginationLinks');
    if (!infoEl || !linksEl) return;

    const total = data.total || 0;
    const startIdx = data.start_index || 0;
    const endIdx = data.end_index || 0;
    const page = data.page || 1;
    const numPages = data.num_pages || 1;

    infoEl.innerHTML = `Mostrando del <strong>${startIdx}</strong> al <strong>${endIdx}</strong> de <strong>${total}</strong> características`;

    let html = '';
    if (data.has_previous) {
        html += `<button type="button" class="page-btn" onclick="cargarDetallesCaracteristicas(1)">&laquo; Primera</button>`;
        html += `<button type="button" class="page-btn" onclick="cargarDetallesCaracteristicas(${page - 1})">&lsaquo; Anterior</button>`;
    } else {
        html += `<span class="page-btn disabled" aria-disabled="true">&laquo; Primera</span>`;
        html += `<span class="page-btn disabled" aria-disabled="true">&lsaquo; Anterior</span>`;
    }

    html += `<span class="page-btn active">Página ${page} de ${numPages}</span>`;

    if (data.has_next) {
        html += `<button type="button" class="page-btn" onclick="cargarDetallesCaracteristicas(${page + 1})">Siguiente &rsaquo;</button>`;
        html += `<button type="button" class="page-btn" onclick="cargarDetallesCaracteristicas(${numPages})">Última &raquo;</button>`;
    } else {
        html += `<span class="page-btn disabled" aria-disabled="true">Siguiente &rsaquo;</span>`;
        html += `<span class="page-btn disabled" aria-disabled="true">Última &raquo;</span>`;
    }

    linksEl.innerHTML = html;
}

function _actualizarEnlaceExportarDetalles(numParte, mes, anio) {
    const btnExport = document.getElementById('btnExportarDetallesExcel');
    if (!btnExport) return;
    const params = new URLSearchParams();
    if (numParte) params.set('num_parte', numParte);
    if (mes) params.set('mes', mes);
    if (anio) params.set('anio', anio);
    const qs = params.toString();
    const baseUrl = getReportesUrls().urlExportarDetallesExcel;
    btnExport.href = qs ? `${baseUrl}?${qs}` : baseUrl;
}

function cargarDetallesCaracteristicas(page = 1) {
    paginaDetallesActual = page;
    const selParte = document.getElementById('detalleFiltroParte');
    const selMes = document.getElementById('detalleFiltroMes');
    const selAnio = document.getElementById('detalleFiltroAnio');
    const selPerPage = document.getElementById('selectPerPageDetalles');
    const tbody = document.getElementById('tbodyDetallesCaracteristicas');

    const numParte = (selParte?.value || '').trim();
    const mes = (selMes?.value || '').trim();
    const anio = (selAnio?.value || '').trim();
    const perPage = (selPerPage?.value || '100').trim();

    _actualizarEnlaceExportarDetalles(numParte, mes, anio);

    if (tbody) {
        tbody.innerHTML = `
            <tr>
                <td colspan="16" class="td-empty-state">
                    <div class="empty-title">⏳ Cargando características inspeccionadas...</div>
                </td>
            </tr>
        `;
    }

    const params = new URLSearchParams();
    if (numParte) params.set('num_parte', numParte);
    if (mes) params.set('mes', mes);
    if (anio) params.set('anio', anio);
    params.set('page', String(page));
    params.set('per_page', perPage);

    const urls = getReportesUrls();
    fetch(`${urls.urlDetallesCaracteristicas}?${params.toString()}`, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(res => res.json().then(data => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
        if (!ok || data.status !== 'success') {
            mostrarToast(data.message || 'No se pudieron cargar las características inspeccionadas.', 'error');
            if (tbody) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="16" class="td-empty-state">
                            <div class="empty-icon">⚠️</div>
                            <div class="empty-title">${escapeHtmlReporte(data.message || 'Error al cargar detalles')}</div>
                        </td>
                    </tr>
                `;
            }
            return;
        }

        const filtros = data.filtros || {};
        const opciones = data.opciones || {};
        _actualizarSelectOpciones(selParte, opciones.num_partes, '-- Todos los Números de Parte --', filtros.num_parte);
        _actualizarSelectOpciones(selAnio, opciones.anios, '-- Todos los Años --', filtros.anio);

        const parteTexto = filtros.num_parte || 'Todos los Números de Parte';
        const badgeHeader = document.getElementById('badgeParteActivaHeader');
        const badgeTabla = document.getElementById('badgeDetalleParteTabla');
        const badgeTotal = document.getElementById('badgeDetalleTotalTabla');
        const badgeInfo = document.getElementById('badgeDetallesFiltroInfo');

        if (badgeHeader) badgeHeader.textContent = parteTexto;
        if (badgeTabla) badgeTabla.textContent = parteTexto;
        if (badgeTotal) badgeTotal.textContent = `${data.total} registros`;
        if (badgeInfo) {
            const extras = [];
            if (filtros.mes && selMes) {
                const mesLabel = selMes.options[selMes.selectedIndex]?.text || filtros.mes;
                extras.push(`Mes: ${mesLabel}`);
            }
            if (filtros.anio) extras.push(`Año: ${filtros.anio}`);
            const detalleFiltroStr = extras.length ? ` · ${extras.join(' · ')}` : ' · Todos los periodos';
            badgeInfo.innerHTML = `<span>⚡ ${escapeHtmlReporte(parteTexto)}${escapeHtmlReporte(detalleFiltroStr)}</span> <span class="badge-filtro-count">(${data.total} resultados)</span>`;
        }

        const detalles = data.detalles || [];
        if (!tbody) return;

        if (!detalles.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="16" class="td-empty-state">
                        <div class="empty-icon">🔍</div>
                        <div class="empty-title">No se encontraron características inspeccionadas</div>
                        <div class="empty-subtitle">Ajuste los filtros de número de parte, mes o año para consultar otros registros.</div>
                    </td>
                </tr>
            `;
            _renderPaginacionDetalles(data);
            return;
        }

        tbody.innerHTML = detalles.map(d => `
            <tr>
                <td class="td-id">${escapeHtmlReporte(d.id_inspeccion)}</td>
                <td class="td-id">#${escapeHtmlReporte(d.id_registro)}</td>
                <td class="td-lote">${escapeHtmlReporte(d.lote || '---')}</td>
                <td class="td-parte">${escapeHtmlReporte(d.num_parte || '---')}</td>
                <td>${escapeHtmlReporte(d.proveedor || 'N/A')}</td>
                <td style="text-align: center;">${d.componente !== null && d.componente !== undefined ? escapeHtmlReporte(d.componente) : '---'}</td>
                <td>${escapeHtmlReporte(d.caracteristica || '---')}</td>
                <td style="text-align: center; font-weight: 700;">${d.lectura !== null && d.lectura !== undefined ? escapeHtmlReporte(d.lectura) : '---'}</td>
                <td style="text-align: center;">${d.intervaloini !== null && d.intervaloini !== undefined ? escapeHtmlReporte(d.intervaloini) : '---'}</td>
                <td style="text-align: center;">${d.intervalofin !== null && d.intervalofin !== undefined ? escapeHtmlReporte(d.intervalofin) : '---'}</td>
                <td>${escapeHtmlReporte(d.met_inspeccion || '---')}</td>
                <td style="text-align: center;">${_renderEstadoBadgeDetalle(d.estado)}</td>
                <td style="white-space: nowrap;">${escapeHtmlReporte(d.fecha_registro || '---')}</td>
                <td>${escapeHtmlReporte(d.inspector || '---')}</td>
                <td style="text-align: center;">${_renderEstadoBadgeDetalle(d.estado_registro)}</td>
                <td>${escapeHtmlReporte(d.descripcion || '—')}</td>
            </tr>
        `).join('');

        _renderPaginacionDetalles(data);
    })
    .catch(err => {
        console.error(err);
        mostrarToast('Error de comunicación al consultar características inspeccionadas.', 'error');
            if (tbody) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="16" class="td-empty-state">
                            <div class="empty-icon">⚠️</div>
                            <div class="empty-title">Error de comunicación con el servidor</div>
                        </td>
                    </tr>
                `;
            }
        });
}


// =============================================================================
// FORMATO FIR-001 (RECHAZADO NO USAR): MODAL, EXCEL Y ENVÍO A DEPARTAMENTOS
// =============================================================================
let correosDepartamentosFir001 = [];
let correosPredeterminadosFir001 = [];
let correosSugerenciasFir001 = [];
let correosSesionInicializadosFir001 = false;

function _inicializarCorreosSesionFir001() {
    if (correosSesionInicializadosFir001) return;
    const cfg = window.REPORTES_CONFIG || {};
    correosPredeterminadosFir001 = Array.isArray(cfg.correosPredeterminadosFir001)
        ? [...cfg.correosPredeterminadosFir001]
        : [];
    correosSugerenciasFir001 = Array.isArray(cfg.correosSugerenciasFir001)
        ? [...cfg.correosSugerenciasFir001]
        : [];
    correosSesionInicializadosFir001 = true;
}

function _sincronizarCorreosSesionFir001() {
    const urls = getReportesUrls();
    if (!urls.urlGuardarCorreosSesionFir001) return;

    correosPredeterminadosFir001 = [...correosDepartamentosFir001];
    const cfg = window.REPORTES_CONFIG || {};
    cfg.correosPredeterminadosFir001 = [...correosPredeterminadosFir001];
    cfg.correosSugerenciasFir001 = [...correosSugerenciasFir001];

    const fd = new FormData();
    fd.append('destinatarios', JSON.stringify(correosDepartamentosFir001));
    fd.append('sugerencias', JSON.stringify(correosSugerenciasFir001));

    fetch(urls.urlGuardarCorreosSesionFir001, {
        method: 'POST',
        headers: {
            'X-CSRFToken': obtenerCsrfToken(),
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: fd
    })
    .then(res => res.ok ? res.json() : null)
    .then(data => {
        if (data && data.status === 'success') {
            if (Array.isArray(data.sugerencias)) {
                correosSugerenciasFir001 = [...data.sugerencias];
                renderizarSugerenciasCorreos();
            }
        }
    })
    .catch(() => {});
}

function _setValorCampoFir001(idEl, valor) {
    const el = document.getElementById(idEl);
    if (el) el.value = valor || '';
}

function _getValorCampoFir001(idEl) {
    const el = document.getElementById(idEl);
    return (el?.value || '').trim();
}

function _mostrarAlertaFir001(mensaje, tipo) {
    const alerta = document.getElementById('alertaFir001Modal');
    if (!alerta) return;
    if (!mensaje) {
        alerta.className = 'fir001-alerta-modal';
        alerta.textContent = '';
        return;
    }
    alerta.className = `fir001-alerta-modal ${tipo === 'success' ? 'exito' : 'error'}`;
    alerta.textContent = mensaje;
}

function abrirModalFir001(btn) {
    const modalFir = document.getElementById('modalFir001');
    if (!modalFir || !btn) return;

    const id = btn.getAttribute('data-id') || '';
    const resumen = document.getElementById('firResumenRegistro');
    if (resumen) resumen.textContent = id ? `Registro #${id}` : 'Registro #---';

    _setValorCampoFir001('firIdRegistro', id);
    _setValorCampoFir001('firNumParte', btn.getAttribute('data-parte') || '');
    _setValorCampoFir001('firDescripcion', btn.getAttribute('data-descripcion') || '');
    _setValorCampoFir001('firFecha', btn.getAttribute('data-fecha') || '');
    _setValorCampoFir001('firInspector', btn.getAttribute('data-inspector') || '');
    _setValorCampoFir001('firCantidad', btn.getAttribute('data-cantidad') || '');
    _setValorCampoFir001('firProveedor', btn.getAttribute('data-proveedor') || '');
    _setValorCampoFir001('firLote', btn.getAttribute('data-lote') || '');
    _setValorCampoFir001('firDefecto', btn.getAttribute('data-defecto') || '');
    _setValorCampoFir001('firMuestraAql', btn.getAttribute('data-muestra') || '');
    const rechazosVal = btn.getAttribute('data-rechazos');
    _setValorCampoFir001('firRechazos', rechazosVal !== null ? rechazosVal : '');
    _setValorCampoFir001('firDev', btn.getAttribute('data-dev') || '');
    _setValorCampoFir001('firBuenas', '');
    _setValorCampoFir001('firRetrabajadas', '');
    _setValorCampoFir001('firMalas', '');
    _setValorCampoFir001('firHorasPersonas', '');
    _setValorCampoFir001('firHorasDuracion', '');
    _setValorCampoFir001('firHorasTotal', '');
    _setValorCampoFir001('firFechaRetrabajo', '');
    _setValorCampoFir001('firResponsable', '');
    _setValorCampoFir001('firFolio', '');

    const urls = getReportesUrls();
    fetch(`${urls.urlFolioFir001}?id_registro=${encodeURIComponent(id)}`, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(res => res.json())
    .then(data => {
        if (data && data.status === 'success' && data.folio !== undefined) {
            _setValorCampoFir001('firFolio', String(data.folio));
        }
    })
    .catch(() => {});

    _inicializarCorreosSesionFir001();
    correosDepartamentosFir001 = [...correosPredeterminadosFir001];
    cerrarCajaCorreoDepartamento();
    renderizarChipsCorreos();
    renderizarSugerenciasCorreos();
    _mostrarAlertaFir001('', '');

    modalFir.classList.add('active');
}

function cerrarModalFir001() {
    const modalFir = document.getElementById('modalFir001');
    if (modalFir) modalFir.classList.remove('active');
}

let timerHorasHombreFir001 = null;
let seqHorasHombreFir001 = 0;

function recalcularHorasHombreFir001() {
    const perRaw = _getValorCampoFir001('firHorasPersonas');
    const hrsRaw = _getValorCampoFir001('firHorasDuracion');
    const totalEl = document.getElementById('firHorasTotal');
    if (!totalEl) return;

    if (timerHorasHombreFir001) {
        clearTimeout(timerHorasHombreFir001);
        timerHorasHombreFir001 = null;
    }

    const seqActual = ++seqHorasHombreFir001;
    if (!perRaw || !hrsRaw) {
        totalEl.value = '';
        return;
    }

    timerHorasHombreFir001 = setTimeout(() => {
        const urls = getReportesUrls();
        const csrfToken = obtenerCsrfToken();
        const fd = new FormData();
        fd.append('horas_personas', perRaw);
        fd.append('horas_duracion', hrsRaw);

        fetch(urls.urlCalcularHorasHombreFir001, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: fd
        })
        .then(res => res.json())
        .then(data => {
            if (seqActual !== seqHorasHombreFir001) return;
            if (data && data.status === 'success') {
                totalEl.value = data.horas_total || '';
            }
        })
        .catch(() => {
            if (seqActual !== seqHorasHombreFir001) return;
            const per = parseFloat(perRaw.replace(',', '.'));
            const hrs = parseFloat(hrsRaw.replace(',', '.'));
            totalEl.value = (!isNaN(per) && !isNaN(hrs) && per >= 0 && hrs >= 0)
                ? String(Math.round(per * hrs * 100) / 100)
                : '';
        });
    }, 100);
}

function validarFormatoCorreo(correo) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo);
}

function correoEnDominioPermitido(correo) {
    const dominios = ['nidec-motor.com', 'nidec-ga.com'];
    const partes = String(correo || '').trim().toLowerCase().split('@');
    if (partes.length !== 2) return false;
    return dominios.includes(partes[1]);
}

function abrirCajaCorreoDepartamento() {
    const row = document.getElementById('firCorreoInputRow');
    const input = document.getElementById('firCorreoInput');
    if (!row || !input) return;
    row.style.display = 'flex';
    input.focus();
}

function cerrarCajaCorreoDepartamento() {
    const row = document.getElementById('firCorreoInputRow');
    const input = document.getElementById('firCorreoInput');
    if (input) input.value = '';
    if (row) row.style.display = 'none';
}

function manejarTeclaCorreoFir001(event) {
    if (event.key === 'Enter' || event.key === ',' || event.key === ';') {
        event.preventDefault();
        agregarCorreoDepartamento();
    } else if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        cerrarCajaCorreoDepartamento();
    }
}

function agregarCorreoDepartamento() {
    const input = document.getElementById('firCorreoInput');
    if (!input || input.disabled) return;

    const raw = (input.value || '').trim();
    if (!raw) return;

    const candidatos = raw.split(/[,;\s]+/).map(c => c.trim()).filter(Boolean);
    const invalidos = [];

    candidatos.forEach(correo => {
        if (!validarFormatoCorreo(correo) || !correoEnDominioPermitido(correo)) {
            invalidos.push(correo);
            return;
        }
        const existe = correosDepartamentosFir001.some(c => c.toLowerCase() === correo.toLowerCase());
        if (!existe) {
            correosDepartamentosFir001.push(correo);
        }
        const existeSug = correosSugerenciasFir001.some(c => c.toLowerCase() === correo.toLowerCase());
        if (!existeSug) {
            correosSugerenciasFir001.push(correo);
        }
    });

    if (invalidos.length) {
        const msgInv = `Correo(s) inválidos o fuera de dominios permitidos (@nidec-motor.com, @nidec-ga.com): ${invalidos.join(', ')}`;
        _mostrarAlertaFir001(msgInv, 'error');
        mostrarToast(msgInv, 'error');
        return;
    }

    cerrarCajaCorreoDepartamento();
    _mostrarAlertaFir001('', '');
    renderizarChipsCorreos();
    renderizarSugerenciasCorreos();
    _sincronizarCorreosSesionFir001();
}

function agregarCorreoSugeridoFir001(btn) {
    const correo = (btn && btn.getAttribute('data-correo') || '').trim();
    if (!correo) return;
    const existe = correosDepartamentosFir001.some(c => c.toLowerCase() === correo.toLowerCase());
    if (!existe) {
        correosDepartamentosFir001.push(correo);
    }
    _mostrarAlertaFir001('', '');
    renderizarChipsCorreos();
    renderizarSugerenciasCorreos();
    _sincronizarCorreosSesionFir001();
}

function eliminarCorreoDepartamento(index) {
    if (index < 0 || index >= correosDepartamentosFir001.length) return;
    const [eliminado] = correosDepartamentosFir001.splice(index, 1);
    if (eliminado && !correosSugerenciasFir001.some(c => c.toLowerCase() === eliminado.toLowerCase())) {
        correosSugerenciasFir001.push(eliminado);
    }
    renderizarChipsCorreos();
    renderizarSugerenciasCorreos();
    _sincronizarCorreosSesionFir001();
}

function renderizarSugerenciasCorreos() {
    const contenedor = document.getElementById('firCorreosSugerencias');
    const datalist = document.getElementById('firCorreosSugerenciasList');

    const activosLower = new Set(correosDepartamentosFir001.map(c => c.toLowerCase()));
    const disponibles = correosSugerenciasFir001.filter(c => !activosLower.has(c.toLowerCase()));

    if (datalist) {
        datalist.innerHTML = disponibles.map(correo => `<option value="${escapeHtmlReporte(correo)}"></option>`).join('');
    }

    if (!contenedor) return;
    if (!disponibles.length) {
        contenedor.style.display = 'none';
        contenedor.innerHTML = '';
        return;
    }

    contenedor.style.display = 'flex';
    contenedor.innerHTML = `
        <span class="fir001-sugerencias-label">Sugerencias:</span>
        ${disponibles.map(correo => `
            <button type="button"
                    class="fir001-sugerencia-btn"
                    data-correo="${escapeHtmlReporte(correo)}"
                    title="Agregar ${escapeHtmlReporte(correo)} por defecto a esta sesión"
                    onclick="agregarCorreoSugeridoFir001(this)">
                + ${escapeHtmlReporte(correo)}
            </button>
        `).join('')}
    `;
}

function renderizarChipsCorreos() {
    const contenedor = document.getElementById('firCorreosChips');
    if (!contenedor) return;

    if (!correosDepartamentosFir001.length) {
        contenedor.innerHTML = '<span style="font-size: 11.5px; color: #64748b;">No hay destinatarios añadidos todavía.</span>';
        return;
    }

    contenedor.innerHTML = correosDepartamentosFir001.map((correo, idx) => `
        <span class="fir001-chip">
            <span>${escapeHtmlReporte(correo)}</span>
            <button type="button" class="fir001-chip-remove" title="Quitar correo" onclick="eliminarCorreoDepartamento(${idx})">&times;</button>
        </span>
    `).join('');
}

function recolectarFormDataFir001() {
    const fd = new FormData();
    const mapa = {
        id_registro: 'firIdRegistro',
        num_parte: 'firNumParte',
        descripcion: 'firDescripcion',
        fecha: 'firFecha',
        inspector: 'firInspector',
        cantidad: 'firCantidad',
        proveedor: 'firProveedor',
        lote: 'firLote',
        defecto: 'firDefecto',
        muestra_aql: 'firMuestraAql',
        rechazos: 'firRechazos',
        dev: 'firDev',
        buenas: 'firBuenas',
        retrabajadas: 'firRetrabajadas',
        malas: 'firMalas',
        horas_personas: 'firHorasPersonas',
        horas_duracion: 'firHorasDuracion',
        horas_total: 'firHorasTotal',
        fecha_retrabajo: 'firFechaRetrabajo',
        responsable: 'firResponsable',
        folio: 'firFolio',
    };
    Object.keys(mapa).forEach(key => {
        fd.append(key, _getValorCampoFir001(mapa[key]));
    });
    return fd;
}

function _descargarBlobArchivo(blob, filename) {
    const urlObj = window.URL.createObjectURL(blob);
    const enlace = document.createElement('a');
    enlace.href = urlObj;
    enlace.download = filename || 'FIR-001_Rechazo.xlsx';
    document.body.appendChild(enlace);
    enlace.click();
    enlace.remove();
    window.URL.revokeObjectURL(urlObj);
}

function _base64ToBlob(base64, mimeType) {
    const byteChars = atob(base64);
    const byteNums = new Array(byteChars.length);
    for (let i = 0; i < byteChars.length; i++) {
        byteNums[i] = byteChars.charCodeAt(i);
    }
    return new Blob([new Uint8Array(byteNums)], { type: mimeType });
}

function _mostrarAlertaFir001Html(htmlMensaje, tipo) {
    const alerta = document.getElementById('alertaFir001Modal');
    if (!alerta) return;
    alerta.className = `fir001-alerta-modal ${tipo === 'success' ? 'exito' : 'error'}`;
    alerta.innerHTML = htmlMensaje;
}

function generarExcelFir001() {
    const btn = document.getElementById('btnGenerarExcelFir001');
    const csrfToken = obtenerCsrfToken();
    const urls = getReportesUrls();
    const fd = recolectarFormDataFir001();

    let textoOriginal = '';
    if (btn) {
        btn.disabled = true;
        textoOriginal = btn.innerHTML;
        btn.innerHTML = '<span>⏳ Generando Excel...</span>';
    }
    _mostrarAlertaFir001('', '');

    fetch(urls.urlGenerarExcelFir001, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: fd
    })
    .then(async res => {
        if (!res.ok) {
            let errMsg = 'No se pudo generar el archivo Excel FIR-001.';
            try {
                const errData = await res.json();
                if (errData.message) errMsg = errData.message;
            } catch (_) {}
            throw new Error(errMsg);
        }
        const disposition = res.headers.get('Content-Disposition') || '';
        const match = disposition.match(/filename="?([^"]+)"?/i);
        const filename = (match && match[1]) ? match[1] : 'FIR-001 Rechazado.xlsx';
        const folioAsignado = res.headers.get('X-FIR001-Folio');
        if (folioAsignado) {
            _setValorCampoFir001('firFolio', folioAsignado);
        }
        const blob = await res.blob();
        return { blob, filename };
    })
    .then(({ blob, filename }) => {
        _descargarBlobArchivo(blob, filename);

        _mostrarAlertaFir001(`✔ Archivo Excel generado correctamente (${filename}).`, 'success');
        mostrarToast(`Excel FIR-001 generado: ${filename}`, 'success');
    })
    .catch(err => {
        _mostrarAlertaFir001(`✖ ${err.message || 'Error al generar Excel FIR-001.'}`, 'error');
        mostrarToast(err.message || 'Error al generar Excel FIR-001.', 'error');
    })
    .finally(() => {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = textoOriginal;
        }
    });
}

function enviarCorreoFir001() {
    const config = window.REPORTES_CONFIG || {};
    if (!config.usuarioTieneEmail) {
        const msg = 'Acceso denegado: Su cuenta no tiene un correo electrónico registrado y válido en el sistema.';
        _mostrarAlertaFir001(`✖ ${msg}`, 'error');
        mostrarToast(msg, 'error');
        return;
    }

    // Si el usuario escribió un correo en el input sin presionar Enter/+ Añadir, intentar incorporarlo primero
    const inputCorreo = document.getElementById('firCorreoInput');
    if (inputCorreo && inputCorreo.value.trim()) {
        agregarCorreoDepartamento();
        if (inputCorreo.value.trim()) {
            return;
        }
    }

    if (!correosDepartamentosFir001.length) {
        const msg = 'Agregue al menos un correo electrónico válido de departamento antes de enviar.';
        _mostrarAlertaFir001(`✖ ${msg}`, 'error');
        mostrarToast(msg, 'error');
        if (inputCorreo) inputCorreo.focus();
        return;
    }

    // Abrir ventana síncronamente para evitar bloqueo de popups al redirigir al correo corporativo
    const ventanaCorreo = window.open('about:blank', '_blank');

    const btn = document.getElementById('btnEnviarCorreoFir001');
    const csrfToken = obtenerCsrfToken();
    const urls = getReportesUrls();
    const fd = recolectarFormDataFir001();
    fd.append('destinatarios', JSON.stringify(correosDepartamentosFir001));

    let textoOriginal = '';
    if (btn) {
        btn.disabled = true;
        textoOriginal = btn.innerHTML;
        btn.innerHTML = '<span>⏳ Abriendo correo...</span>';
    }
    _mostrarAlertaFir001('', '');

    fetch(urls.urlEnviarCorreoFir001, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: fd
    })
    .then(res => res.json().then(data => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
        if (!ok || data.status !== 'success') {
            if (ventanaCorreo && !ventanaCorreo.closed) ventanaCorreo.close();
            const errMsg = data.message || 'No se pudo abrir la redacción de correo para los departamentos.';
            _mostrarAlertaFir001(`✖ ${errMsg}`, 'error');
            mostrarToast(errMsg, 'error');
            return;
        }

        if (data.folio) {
            _setValorCampoFir001('firFolio', String(data.folio));
        }

        const urlsCompose = data.urls_correo || {};
        const composeUrl = data.url_redaccion || urlsCompose[data.proveedor] || urlsCompose.outlook || '';

        if (composeUrl) {
            if (ventanaCorreo && !ventanaCorreo.closed) {
                ventanaCorreo.location.href = composeUrl;
            } else {
                window.open(composeUrl, '_blank', 'noopener');
            }
        } else if (ventanaCorreo && !ventanaCorreo.closed) {
            ventanaCorreo.close();
        }

        const linkHtml = composeUrl
            ? ` <a href="${escapeHtmlReporte(composeUrl)}" target="_blank" rel="noopener" style="font-weight: 800; text-decoration: underline; color: inherit;">Abrir correo nuevamente</a>`
            : '';
        _mostrarAlertaFir001Html(`✔ ${escapeHtmlReporte(data.message)}${linkHtml}`, 'success');
        mostrarToast(data.message, 'success');
    })
    .catch(() => {
        if (ventanaCorreo && !ventanaCorreo.closed) ventanaCorreo.close();
        const errMsg = 'Error de comunicación con el servidor al intentar abrir el correo.';
        _mostrarAlertaFir001(`✖ ${errMsg}`, 'error');
        mostrarToast(errMsg, 'error');
    })
    .finally(() => {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = textoOriginal;
        }
    });
}

