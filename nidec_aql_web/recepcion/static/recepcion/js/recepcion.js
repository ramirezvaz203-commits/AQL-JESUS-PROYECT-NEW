/**
 * ==============================================================================
 * NIDEC AQL - LÓGICA FRONTEND DE RECEPCIÓN E IMPORTACIÓN DE ALMACÉN
 * - Previene doble submit en subida de Excel.
 * - Manejo de Drag & Drop y previsualización con pre-análisis de partes y filas.
 * - Configuración individual de Prioridad (Urgente / Normal) y Tipo (Reynosa / Monterrey) por cada fila detectada.
 * - Edición Inline en tiempo real con Fetch AJAX (Enter o Blur).
 * - Protección del número de Item (No editable).
 * - Paginación y Exportación a Excel (.xlsx).
 * - Notificaciones Toast dinámicas (Verde institucional Nidec).
 * ==============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    initDobleSubmitPrevention();
    initFileSelectorFeedback();
    initInlineEditing();
    initModalEliminarListeners();
    initFiltrosAvanzados();
});

// Estado global de previsualización de filas de Excel y modal de eliminación
let filasExcelCache = [];
let indicesFilasDescartadas = new Set();
let lotePendienteEliminar = null;

/**
 * Obtiene el token CSRF de las cookies o del input oculto de Django.
 */
function getCsrfToken() {
    const inputToken = document.querySelector('[name=csrfmiddlewaretoken]');
    if (inputToken) {
        return inputToken.value;
    }
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.startsWith('csrftoken=')) {
            return decodeURIComponent(cookie.substring('csrftoken='.length));
        }
    }
    return '';
}

/**
 * REQUISITO: CERO DOBLES CARGAS
 * Bloquea el botón de "Importar Excel" inmediatamente al hacer clic
 * y cambia el texto a "Procesando..." con animación de spinner.
 */
function initDobleSubmitPrevention() {
    const formUpload = document.getElementById('form-upload-excel');
    const btnImportar = document.getElementById('btn-importar');
    const inputArchivo = document.getElementById('input-archivo-excel');

    if (!formUpload || !btnImportar) return;

    formUpload.addEventListener('submit', function (e) {
        if (!inputArchivo || !inputArchivo.files || inputArchivo.files.length === 0) {
            e.preventDefault();
            mostrarToast('Por favor seleccione un archivo Excel (.xlsx o .xls) antes de importar.', 'error');
            return false;
        }

        if (filasExcelCache.length > 0 && indicesFilasDescartadas.size >= filasExcelCache.length) {
            e.preventDefault();
            mostrarToast('Ha descartado todas las filas del archivo. Restaure al menos una fila para importar.', 'error');
            return false;
        }

        // Bloqueo inmediato del botón
        btnImportar.disabled = true;
        btnImportar.innerHTML = '<span class="spinner-btn"></span> Procesando archivo Excel e inyectando datos...';
        btnImportar.style.opacity = '0.75';
        btnImportar.style.cursor = 'not-allowed';
    });
}

/**
 * Muestra el nombre y peso del archivo seleccionado en el dropzone,
 * y activa el pre-análisis automático del archivo Excel vía AJAX.
 */
function initFileSelectorFeedback() {
    const inputArchivo = document.getElementById('input-archivo-excel');
    const infoContainer = document.getElementById('archivo-info');
    const nombreSpan = document.getElementById('archivo-nombre-texto');
    const dropzone = document.getElementById('dropzone-excel');

    if (!inputArchivo) return;

    inputArchivo.addEventListener('change', function () {
        if (this.files && this.files.length > 0) {
            const archivo = this.files[0];
            const tamanoKb = (archivo.size / 1024).toFixed(1);
            if (nombreSpan) {
                nombreSpan.textContent = `${archivo.name} (${tamanoKb} KB)`;
            }
            if (infoContainer) {
                infoContainer.style.display = 'flex';
            }

            // Iniciar análisis inteligente del archivo Excel
            analizarArchivoExcel(archivo);
        }
    });

    if (dropzone) {
        ['dragenter', 'dragover'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzone.classList.add('dragover');
            });
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzone.classList.remove('dragover');
            });
        });
    }
}

/**
 * REQUISITO DINÁMICO: Pre-análisis del archivo Excel
 * Detecta cada fila válida y permite definir prioridad y planta antes de importar.
 */
function analizarArchivoExcel(archivo) {
    const loadingBox = document.getElementById('analisis-loading');
    const contenedorPartes = document.getElementById('contenedor-analisis-partes');
    const tbodyPartes = document.getElementById('tbody-partes-detectadas');
    const tituloTexto = document.getElementById('analisis-titulo-texto');
    const fallbackBox = document.getElementById('opciones-generales-fallback');
    const inputsDescartadasWrap = document.getElementById('inputs-filas-descartadas');
    const btnImportar = document.getElementById('btn-importar');

    if (!loadingBox || !contenedorPartes || !tbodyPartes) return;

    loadingBox.style.display = 'flex';
    contenedorPartes.style.display = 'none';
    filasExcelCache = [];
    indicesFilasDescartadas.clear();
    if (inputsDescartadasWrap) {
        inputsDescartadasWrap.innerHTML = '';
    }
    if (btnImportar) {
        btnImportar.disabled = false;
    }

    const formData = new FormData();
    formData.append('archivo_excel', archivo);

    fetch('/recepcion/api/analizar-archivo/', {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCsrfToken(),
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        loadingBox.style.display = 'none';

        if (data.status === 'success' && data.filas && data.filas.length > 0) {
            filasExcelCache = data.filas;
            renderizarFilasDetectadasExcel();

            contenedorPartes.style.display = 'block';
            if (fallbackBox) {
                fallbackBox.style.display = 'none';
            }
            mostrarToast(`Excel analizado: ${data.total_partes} números de parte detectados con ${data.total_filas} filas.`, 'success');
        } else {
            if (fallbackBox) fallbackBox.style.display = 'block';
            mostrarToast(data.mensaje || 'No se pudieron extraer los números de parte del archivo.', 'error');
        }
    })
    .catch(err => {
        loadingBox.style.display = 'none';
        if (fallbackBox) fallbackBox.style.display = 'block';
        console.error('Error al analizar archivo:', err);
    });
}

/**
 * Renderiza las filas activas (no descartadas) en la tabla de pre-análisis del archivo Excel.
 */
function renderizarFilasDetectadasExcel() {
    const tbodyPartes = document.getElementById('tbody-partes-detectadas');
    if (!tbodyPartes) return;

    // Preservar selecciones previas de Prioridad y Tipo antes de re-renderizar
    const prioPrevias = {};
    const tipoPrevios = {};
    tbodyPartes.querySelectorAll('.select-prio-item').forEach(sel => {
        prioPrevias[sel.name] = sel.value;
    });
    tbodyPartes.querySelectorAll('.select-tipo-item').forEach(sel => {
        tipoPrevios[sel.name] = sel.value;
    });

    tbodyPartes.innerHTML = '';

    const filasActivas = filasExcelCache.filter(f => !indicesFilasDescartadas.has(f.indice));

    if (filasActivas.length === 0) {
        const trVacio = document.createElement('tr');
        trVacio.innerHTML = `
            <td colspan="7" style="text-align: center; padding: 28px 16px; color: #64748b;">
                <div style="font-weight: 700; color: #334155; margin-bottom: 6px;">Todas las filas del archivo fueron descartadas</div>
                <button type="button" class="btn-bulk-mini btn-bulk-restaurar" onclick="restaurarFilasDescartadasExcel()">
                    ↺ Restaurar todas las filas (${filasExcelCache.length})
                </button>
            </td>
        `;
        tbodyPartes.appendChild(trVacio);
    } else {
        filasActivas.forEach(fila => {
            const prioKey = `prio_fila_${fila.indice}`;
            const tipoKey = `tipo_fila_${fila.indice}`;
            const prioVal = prioPrevias[prioKey] || '2';
            const tipoVal = tipoPrevios[tipoKey] || '10';

            const tr = document.createElement('tr');
            tr.id = `fila-excel-preview-${fila.indice}`;
            tr.dataset.indice = fila.indice;
            tr.dataset.item = fila.item;
            tr.innerHTML = `
                <td style="text-align: center;">
                    <span class="badge-filas-detectadas">Fila ${fila.fila_excel}</span>
                </td>
                <td>
                    <div class="parte-detectada-item">
                        <span class="icon-chip">🔹</span>
                        <strong>${escaparHtml(fila.item)}</strong>
                    </div>
                </td>
                <td style="text-align: right; font-weight: 700; color: #0f172a;">
                    ${Number(fila.cantidad).toLocaleString('en-US')}
                </td>
                <td style="font-size: 13px; color: #475569;">
                    ${escaparHtml(fila.proveedor || 'N/A')}
                </td>
                <td style="text-align: center;">
                    <select name="${prioKey}" class="select-parte-config select-prio-item ${prioVal === '1' ? 'prio-urgente-activa' : ''}" onchange="actualizarEstiloSelectPrio(this)">
                        <option value="2" ${prioVal !== '1' ? 'selected' : ''}>NORMAL</option>
                        <option value="1" ${prioVal === '1' ? 'selected' : ''}>🔥 URGENTE</option>
                    </select>
                </td>
                <td style="text-align: center;">
                    <select name="${tipoKey}" class="select-parte-config select-tipo-item">
                        <option value="10" ${tipoVal !== '20' ? 'selected' : ''}>10 - Reynosa</option>
                        <option value="20" ${tipoVal === '20' ? 'selected' : ''}>20 - Embraco Mty</option>
                    </select>
                </td>
                <td style="text-align: center;">
                    <button type="button"
                            class="btn-descartar-fila"
                            onclick="descartarFilaExcel(${fila.indice}, ${fila.fila_excel}, '${escaparHtml(fila.item)}')"
                            title="Descartar esta fila para que no sea importada">
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <line x1="18" y1="6" x2="6" y2="18"></line>
                            <line x1="6" y1="6" x2="18" y2="18"></line>
                        </svg>
                        <span>Descartar</span>
                    </button>
                </td>
            `;
            tbodyPartes.appendChild(tr);
        });
    }

    actualizarResumenFilasDetectadas();
}

/**
 * Descarta una fila específica en la previsualización del Excel para que no se cargue en BD.
 */
function descartarFilaExcel(indice, filaExcel, itemNombre) {
    indicesFilasDescartadas.add(Number(indice));

    const inputsDescartadasWrap = document.getElementById('inputs-filas-descartadas');
    if (inputsDescartadasWrap && !document.getElementById(`input-descartada-${indice}`)) {
        const inputHidden = document.createElement('input');
        inputHidden.type = 'hidden';
        inputHidden.name = 'filas_descartadas';
        inputHidden.id = `input-descartada-${indice}`;
        inputHidden.value = String(indice);
        inputsDescartadasWrap.appendChild(inputHidden);
    }

    const filaDom = document.getElementById(`fila-excel-preview-${indice}`);
    if (filaDom) {
        filaDom.classList.add('fila-anim-descartar');
        setTimeout(() => {
            renderizarFilasDetectadasExcel();
        }, 180);
    } else {
        renderizarFilasDetectadasExcel();
    }

    mostrarToast(`Fila ${filaExcel} (${itemNombre}) descartada del lote a importar.`, 'success');
}

/**
 * Restaura todas las filas descartadas en la tabla de previsualización del Excel.
 */
function restaurarFilasDescartadasExcel() {
    const cantidadRestaurada = indicesFilasDescartadas.size;
    indicesFilasDescartadas.clear();

    const inputsDescartadasWrap = document.getElementById('inputs-filas-descartadas');
    if (inputsDescartadasWrap) {
        inputsDescartadasWrap.innerHTML = '';
    }

    renderizarFilasDetectadasExcel();
    if (cantidadRestaurada > 0) {
        mostrarToast(`Se restauraron ${cantidadRestaurada} fila(s) en la previsualización.`, 'success');
    }
}

/**
 * Actualiza los contadores de filas activas, partes únicas, botón de restaurar y botón de importar.
 */
function actualizarResumenFilasDetectadas() {
    const tituloTexto = document.getElementById('analisis-titulo-texto');
    const btnRestaurar = document.getElementById('btn-restaurar-filas-excel');
    const spanConteoDescartadas = document.getElementById('conteo-descartadas-excel');
    const btnImportar = document.getElementById('btn-importar');

    const filasActivas = filasExcelCache.filter(f => !indicesFilasDescartadas.has(f.indice));
    const partesUnicasActivas = new Set(filasActivas.map(f => String(f.item || '').trim().toUpperCase())).size;
    const totalDescartadas = indicesFilasDescartadas.size;

    if (tituloTexto) {
        const notaDescartadas = totalDescartadas > 0
            ? ` <span class="badge-descartadas-resumen">${totalDescartadas} descartada(s)</span>`
            : '';
        tituloTexto.innerHTML = `Materiales Detectados en el Archivo: <strong>${partesUnicasActivas}</strong> números de parte distintos (<strong>${filasActivas.length}</strong> filas a importar)${notaDescartadas}`;
    }

    if (btnRestaurar && spanConteoDescartadas) {
        spanConteoDescartadas.textContent = String(totalDescartadas);
        btnRestaurar.style.display = totalDescartadas > 0 ? 'inline-flex' : 'none';
    }

    if (btnImportar) {
        btnImportar.disabled = (filasExcelCache.length > 0 && filasActivas.length === 0);
    }
}

/**
 * Permite descartar por completo el archivo Excel seleccionado y volver al estado inicial.
 */
function descartarArchivoSeleccionado() {
    const inputArchivo = document.getElementById('input-archivo-excel');
    const infoContainer = document.getElementById('archivo-info');
    const contenedorPartes = document.getElementById('contenedor-analisis-partes');
    const tbodyPartes = document.getElementById('tbody-partes-detectadas');
    const fallbackBox = document.getElementById('opciones-generales-fallback');
    const inputsDescartadasWrap = document.getElementById('inputs-filas-descartadas');
    const btnImportar = document.getElementById('btn-importar');

    if (inputArchivo) inputArchivo.value = '';
    if (infoContainer) infoContainer.style.display = 'none';
    if (contenedorPartes) contenedorPartes.style.display = 'none';
    if (tbodyPartes) tbodyPartes.innerHTML = '';
    if (fallbackBox) fallbackBox.style.display = 'block';
    if (inputsDescartadasWrap) inputsDescartadasWrap.innerHTML = '';
    if (btnImportar) btnImportar.disabled = false;

    filasExcelCache = [];
    indicesFilasDescartadas.clear();

    mostrarToast('Archivo Excel descartado.', 'success');
}

function escaparHtml(valor) {
    return String(valor).replace(/[&<>"']/g, caracter => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    })[caracter]);
}

/**
 * Acciones rápidas en lote para la tabla de partes detectadas
 */
function aplicarPrioridadTodos(valor) {
    const selects = document.querySelectorAll('.select-prio-item');
    selects.forEach(sel => {
        sel.value = String(valor);
        actualizarEstiloSelectPrio(sel);
    });
    mostrarToast(`Se asignó prioridad ${valor === 1 ? 'URGENTE' : 'NORMAL'} a todas las filas.`, 'success');
}

function aplicarTipoTodos(valor) {
    const selects = document.querySelectorAll('.select-tipo-item');
    selects.forEach(sel => {
        sel.value = String(valor);
    });
    mostrarToast(`Se asignó Planta ${valor === 10 ? '10 (Reynosa)' : '20 (Embraco Monterrey)'} a todas las filas.`, 'success');
}

function actualizarEstiloSelectPrio(sel) {
    if (sel.value === '1') {
        sel.classList.add('prio-urgente-activa');
    } else {
        sel.classList.remove('prio-urgente-activa');
    }
}

/**
 * REQUISITO: CERO RECARGAS (INLINE EDITING VÍA AJAX)
 * Captura cambios en campos editables al presionar Enter o perder foco (blur),
 * y en los dropdowns de Prioridad y Tipo (Planta) al cambiar su valor.
 */
function initInlineEditing() {
    const tabla = document.getElementById('tabla-materiales');
    if (!tabla) return;

    const apiUrl = tabla.dataset.apiUrl || '/recepcion/api/actualizar-material/';

    // 1. Manejo de inputs de texto y cantidad (qty, Supplier, s_transaction)
    const inputsEditables = tabla.querySelectorAll('.input-inline-editable');
    inputsEditables.forEach(input => {
        input.addEventListener('focus', function () {
            this.dataset.original = this.value.trim();
        });

        input.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                this.blur();
            } else if (e.key === 'Escape') {
                if (this.dataset.original !== undefined) {
                    this.value = this.dataset.original;
                }
                this.blur();
            }
        });

        input.addEventListener('blur', function () {
            const nuevoValor = this.value.trim();
            const valorOriginal = this.dataset.original !== undefined ? this.dataset.original : '';

            if (nuevoValor !== valorOriginal) {
                enviarActualizacionAjax(this, apiUrl);
            }
        });
    });

    // 2. Manejo de selects de Prioridad (1 = URGENTE / 2 = NORMAL)
    const selectsPrioridad = tabla.querySelectorAll('.select-prioridad-inline');
    selectsPrioridad.forEach(select => {
        select.dataset.original = select.value;
        select.addEventListener('change', function () {
            actualizarClasePrioridad(this);
            enviarActualizacionAjax(this, apiUrl);
        });
    });

    // 3. Manejo de selects de Tipo / Planta (10 = Reynosa / 20 = Embraco Monterrey)
    const selectsTipo = tabla.querySelectorAll('.select-tipo-inline');
    selectsTipo.forEach(select => {
        select.dataset.original = select.value;
        select.addEventListener('change', function () {
            actualizarClaseTipo(this);
            enviarActualizacionAjax(this, apiUrl);
        });
    });
}

/**
 * Ajusta los estilos visuales del select según la prioridad elegida.
 */
function actualizarClasePrioridad(selectElement) {
    if (selectElement.value === '1') {
        selectElement.classList.remove('prioridad-normal');
        selectElement.classList.add('prioridad-urgente');
    } else {
        selectElement.classList.remove('prioridad-urgente');
        selectElement.classList.add('prioridad-normal');
    }
}

/**
 * Ajusta los estilos visuales del select de Tipo / Planta (10 Reynosa / 20 Embraco).
 */
function actualizarClaseTipo(selectElement) {
    if (selectElement.value === '20') {
        selectElement.classList.remove('tipo-reynosa');
        selectElement.classList.add('tipo-embraco');
    } else {
        selectElement.classList.remove('tipo-embraco');
        selectElement.classList.add('tipo-reynosa');
    }
}

/**
 * Envía la actualización del campo al backend vía Fetch (AJAX)
 */
function enviarActualizacionAjax(elemento, apiUrl) {
    const id = elemento.dataset.id;
    const campo = elemento.dataset.campo;
    const valor = elemento.value.trim();

    elemento.classList.add('guardando');
    elemento.classList.remove('guardado-exito', 'guardado-error');

    const payload = {
        id: id,
        campo: campo,
        valor: valor
    };

    fetch(apiUrl, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify(payload)
    })
    .then(response => {
        return response.json().then(data => ({
            ok: response.ok,
            status: response.status,
            data: data
        }));
    })
    .then(res => {
        elemento.classList.remove('guardando');

        if (res.ok && res.data.status === 'success') {
            elemento.dataset.original = res.data.valor !== undefined ? res.data.valor : valor;
            if (elemento.tagName.toLowerCase() === 'input') {
                elemento.value = res.data.valor !== undefined ? res.data.valor : valor;
            }

            elemento.classList.add('guardado-exito');
            setTimeout(() => elemento.classList.remove('guardado-exito'), 1500);

            mostrarToast(res.data.mensaje || `Campo ${campo} actualizado con éxito.`, 'success');
        } else {
            manejarErrorActualizacion(elemento, res.data.mensaje || 'No se pudo guardar el cambio.');
        }
    })
    .catch(error => {
        elemento.classList.remove('guardando');
        manejarErrorActualizacion(elemento, 'No se pudo conectar con el sistema. Intente nuevamente.');
        console.error('Error de red:', error);
    });
}

/**
 * Revierte el valor original y notifica el error en caso de falla.
 */
function manejarErrorActualizacion(elemento, mensajeError) {
    if (elemento.dataset.original !== undefined) {
        elemento.value = elemento.dataset.original;
    }
    if (elemento.tagName.toLowerCase() === 'select') {
        if (elemento.dataset.campo === 'Prioridad') {
            actualizarClasePrioridad(elemento);
        } else if (elemento.dataset.campo === 'tipo') {
            actualizarClaseTipo(elemento);
        }
    }

    elemento.classList.add('guardado-error');
    setTimeout(() => elemento.classList.remove('guardado-error'), 2000);

    mostrarToast(mensajeError, 'error');
}

/**
 * ==============================================================================
 * ELIMINACIÓN DE LOTE RECIBIDO EN LA SECCIÓN PAGINADA Y BASE DE DATOS
 * ==============================================================================
 */
function initModalEliminarListeners() {
    const modal = document.getElementById('modal-confirmar-eliminar');
    if (modal) {
        modal.addEventListener('click', function (e) {
            if (e.target === modal) {
                cerrarModalEliminarLote();
            }
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            const modalActivo = document.getElementById('modal-confirmar-eliminar');
            if (modalActivo && modalActivo.style.display !== 'none') {
                cerrarModalEliminarLote();
            }
        }
    });
}

function confirmarEliminarLote(boton) {
    if (!boton) return;

    const idHist = boton.dataset.id || '';
    const idMat = boton.dataset.matId || '';
    const itemNombre = boton.dataset.item || 'N/A';
    const qtyVal = boton.dataset.qty || '0';

    lotePendienteEliminar = {
        id: idHist,
        mat_id: idMat,
        item: itemNombre,
        qty: qtyVal,
        boton: boton
    };

    const modal = document.getElementById('modal-confirmar-eliminar');
    const spanId = document.getElementById('modal-elim-id');
    const spanItem = document.getElementById('modal-elim-item');
    const spanQty = document.getElementById('modal-elim-qty');
    const btnConfirmar = document.getElementById('btn-confirmar-eliminar-db');

    if (spanId) spanId.textContent = `#${idHist}`;
    if (spanItem) spanItem.textContent = itemNombre;
    if (spanQty) spanQty.textContent = Number(qtyVal).toLocaleString('en-US');
    if (btnConfirmar) {
        btnConfirmar.disabled = false;
        btnConfirmar.innerHTML = 'Sí, Eliminar Lote';
    }

    if (modal) {
        modal.style.display = 'flex';
    }
}

function cerrarModalEliminarLote() {
    const modal = document.getElementById('modal-confirmar-eliminar');
    if (modal) {
        modal.style.display = 'none';
    }
    lotePendienteEliminar = null;
}

function ejecutarEliminarLote() {
    if (!lotePendienteEliminar) return;

    const tabla = document.getElementById('tabla-materiales');
    const deleteUrl = (tabla && tabla.dataset.deleteUrl) || '/recepcion/api/eliminar-material/';
    const btnConfirmar = document.getElementById('btn-confirmar-eliminar-db');
    const datosLote = { ...lotePendienteEliminar };

    if (btnConfirmar) {
        btnConfirmar.disabled = true;
        btnConfirmar.innerHTML = '<span class="spinner-btn"></span> Eliminando...';
    }

    fetch(deleteUrl, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify({
            id: datosLote.id,
            mat_id: datosLote.mat_id
        })
    })
    .then(response => {
        return response.json().then(data => ({
            ok: response.ok,
            status: response.status,
            data: data
        }));
    })
    .then(res => {
        if (res.ok && res.data.status === 'success') {
            cerrarModalEliminarLote();

            const filaTr = document.getElementById(`fila-recepcion-${datosLote.id}`)
                || (datosLote.boton ? datosLote.boton.closest('tr') : null);
            if (filaTr) {
                filaTr.classList.add('fila-anim-eliminar');
            }

            mostrarToast(res.data.mensaje || `Lote #${datosLote.id} eliminado correctamente.`, 'success');

            // Refrescar la tabla paginada, controles de paginación y métricas desde el servidor
            setTimeout(() => {
                refrescarTablaPaginada();
            }, 220);
        } else {
            if (btnConfirmar) {
                btnConfirmar.disabled = false;
                btnConfirmar.innerHTML = 'Sí, Eliminar Lote';
            }
            mostrarToast((res.data && res.data.mensaje) || 'No se pudo eliminar el lote.', 'error');
        }
    })
    .catch(err => {
        if (btnConfirmar) {
            btnConfirmar.disabled = false;
            btnConfirmar.innerHTML = 'Sí, Eliminar Lote';
        }
        console.error('Error al eliminar lote:', err);
        mostrarToast('Error de conexión al intentar eliminar el lote.', 'error');
    });
}

/**
 * Re-consulta la página actual en segundo plano para re-iterar la tabla paginada,
 * los contadores de paginación y las tarjetas de métricas tras eliminar un lote en BD.
 */
function refrescarTablaPaginada() {
    fetch(window.location.href, {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(res => res.text())
    .then(html => {
        const parser = new DOMParser();
        const doc = parser.parseFromString(html, 'text/html');

        const nuevoTbody = doc.querySelector('#tabla-materiales tbody');
        const actualTbody = document.querySelector('#tabla-materiales tbody');
        if (nuevoTbody && actualTbody) {
            actualTbody.innerHTML = nuevoTbody.innerHTML;
        }

        const nuevaPaginacion = doc.querySelector('.pagination-wrap');
        const actualPaginacion = document.querySelector('.pagination-wrap');
        if (nuevaPaginacion && actualPaginacion) {
            actualPaginacion.innerHTML = nuevaPaginacion.innerHTML;
        }

        const nuevaSubbar = doc.querySelector('.filtros-subbar');
        const actualSubbar = document.querySelector('.filtros-subbar');
        if (nuevaSubbar && actualSubbar) {
            actualSubbar.innerHTML = nuevaSubbar.innerHTML;
        }

        const nuevasMetricas = doc.querySelector('.metricas-column');
        const actualesMetricas = document.querySelector('.metricas-column');
        if (nuevasMetricas && actualesMetricas) {
            actualesMetricas.innerHTML = nuevasMetricas.innerHTML;
        }

        initInlineEditing();
    })
    .catch(err => {
        console.error('Error al refrescar tabla paginada:', err);
        window.location.reload();
    });
}

/**
 * Control y mejoras interactivas para los filtros de recepción
 * Permite buscar al presionar Enter en cualquier campo y limpiar rápidamente.
 */
function initFiltrosAvanzados() {
    const formFiltros = document.getElementById('formFiltrosRecepcion');
    if (!formFiltros) return;
    // Detectar Enter en los nuevos inputs de filtro para submit inmediato
    const inputsFiltro = formFiltros.querySelectorAll('.filtro-input');
    inputsFiltro.forEach(input => {
        input.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                formFiltros.submit();
            }
        });
    });
    }

/**
 * SISTEMA DE NOTIFICACIONES TOAST (VERDE NIDEC)
 */
function mostrarToast(mensaje, tipo = 'success') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast-notificacion ${tipo === 'error' ? 'toast-error' : ''}`;

    const icono = tipo === 'success' ? '✔' : '✖';

    toast.innerHTML = `
        <span class="toast-icono">${icono}</span>
        <span class="toast-mensaje">${mensaje}</span>
        <button type="button" class="toast-cerrar" aria-label="Cerrar">&times;</button>
    `;

    const btnCerrar = toast.querySelector('.toast-cerrar');
    btnCerrar.addEventListener('click', () => descartarToast(toast));

    container.appendChild(toast);

    setTimeout(() => {
        descartarToast(toast);
    }, 3500);
}

function descartarToast(toast) {
    if (!toast || toast.classList.contains('toast-salida')) return;
    toast.classList.add('toast-salida');
    toast.addEventListener('animationend', () => {
        if (toast.parentNode) {
            toast.parentNode.removeChild(toast);
        }
    });
}
