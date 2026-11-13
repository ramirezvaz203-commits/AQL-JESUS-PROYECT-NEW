/**
 * ============================================================================
 * LÓGICA FRONTEND: MÓDULO DE HERRAMIENTAS DISPONIBLES (INSPECCIÓN RECIBOS)
 * Permite visualizar y editar en línea los datos de calibración y
 * disponibilidad de todas las herramientas en `tbl_herramientas`.
 * ============================================================================
 */

/**
 * Extrae el token CSRF desde las cookies del navegador para autenticar
 * peticiones POST AJAX ante el middleware CSRF de Django.
 * @returns {string} Token CSRF o cadena vacía.
 */
function obtenerCsrfToken() {
    const name = 'csrftoken';
    const cookies = document.cookie ? document.cookie.split(';') : [];
    for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === (name + '=')) {
            return decodeURIComponent(cookie.substring(name.length + 1));
        }
    }
    return '';
}

/**
 * Renderiza una notificación flotante temporal (Toast) en la esquina inferior derecha.
 * @param {string} mensaje - Texto informativo a mostrar.
 * @param {string} tipo - 'success' o 'error'.
 */
function mostrarToast(mensaje, tipo = 'success') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast-msg ${tipo === 'error' ? 'error' : 'success'}`;
    toast.textContent = mensaje;
    container.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3500);
}

/**
 * Sincroniza las tarjetas superiores de indicadores KPI en el DOM sin recargar la página.
 * @param {Object} kpis - Objeto con conteos globales devuelto por el servidor.
 */
function actualizarKPIsDOM(kpis) {
    if (!kpis) return;
    const elTipos = document.getElementById('kpi-total-tipos');
    const elUnidades = document.getElementById('kpi-total-unidades');
    const elConStock = document.getElementById('kpi-con-stock');
    const elSinStock = document.getElementById('kpi-sin-stock');

    if (elTipos && kpis.total_tipos !== undefined) elTipos.textContent = kpis.total_tipos;
    if (elUnidades && kpis.total_unidades !== undefined) elUnidades.textContent = kpis.total_unidades;
    if (elConStock && kpis.con_stock !== undefined) elConStock.textContent = kpis.con_stock;
    if (elSinStock && kpis.sin_stock !== undefined) elSinStock.textContent = kpis.sin_stock;
}

/**
 * Sincroniza todos los inputs y badges visuales de una fila de la tabla.
 * @param {Object} herramienta - Datos actualizados de la herramienta.
 */
function actualizarFilaDOM(herramienta) {
    if (!herramienta) return;
    const id = herramienta.id_herramienta;
    const cant = parseInt(herramienta.cantidad_disponible, 10) || 0;

    const elGageNid = document.getElementById(`gage-nid-${id}`);
    if (elGageNid) {
        elGageNid.textContent = herramienta.gage_nid ? herramienta.gage_nid : `#${id}`;
    }

    const mapaInputs = {
        [`input-desc-${id}`]: herramienta.descripcion || '',
        [`input-estado-cal-${id}`]: herramienta.estado_cal || '',
        [`input-ultima-cal-${id}`]: herramienta.ultima_cal || '',
        [`input-proxima-cal-${id}`]: herramienta.proxima_cal || '',
        [`input-tipo-cal-${id}`]: herramienta.tipo_cal || '',
        [`input-condicion-${id}`]: herramienta.condicion || '',
        [`input-cant-${id}`]: cant,
    };

    Object.entries(mapaInputs).forEach(([inputId, valor]) => {
        const el = document.getElementById(inputId);
        if (el) {
            el.value = valor;
            if (el.dataset) el.dataset.prev = String(valor);
        }
    });

    const elFila = document.getElementById(`fila-herramienta-${id}`);
    if (elFila) {
        elFila.dataset.cantidad = String(cant);
    }

    const elDot = document.getElementById(`dot-${id}`);
    if (elDot) {
        elDot.className = `herramienta-dot ${cant > 0 ? 'dot-ok' : 'dot-zero'}`;
    }

    const elEstado = document.getElementById(`estado-cell-${id}`);
    if (elEstado) {
        if (cant > 0) {
            elEstado.innerHTML = `<span class="badge-disp badge-disponible">Disponible (${cant})</span>`;
        } else {
            elEstado.innerHTML = `<span class="badge-disp badge-agotado">No Disponible (0)</span>`;
        }
    }
}

/**
 * Resalta brevemente un input cuando su cambio se persiste en MySQL.
 * @param {HTMLElement} inputEl - Elemento input modificado.
 */
function marcarInputGuardado(inputEl) {
    if (!inputEl) return;
    inputEl.classList.remove('input-guardado');
    void inputEl.offsetWidth;
    inputEl.classList.add('input-guardado');
    setTimeout(() => {
        inputEl.classList.remove('input-guardado');
    }, 1200);
}

/**
 * Guarda en el backend cualquier campo editable de la tabla al modificarse su input.
 * @param {number} idHerramienta - ID primario en `tbl_herramientas`.
 * @param {string} campo - Nombre del campo del modelo a actualizar.
 * @param {HTMLInputElement} inputEl - Input disparador del cambio.
 */
function guardarCampoHerramienta(idHerramienta, campo, inputEl) {
    if (!inputEl) return;

    let valor = inputEl.value;
    if (campo === 'descripcion') {
        valor = valor.trim().toUpperCase();
        if (!valor) {
            mostrarToast('La descripción no puede quedar vacía.', 'error');
            inputEl.value = inputEl.dataset.prev || '';
            return;
        }
        inputEl.value = valor;
    } else if (inputEl.type === 'text') {
        valor = valor.trim();
        inputEl.value = valor;
    }

    fetch(window.HERRAMIENTAS_CONFIG.urlActualizar, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify({
            id_herramienta: idHerramienta,
            [campo]: valor
        })
    })
    .then(res => res.json())
    .then(data => {
        if (data.status === 'success') {
            actualizarFilaDOM(data.herramienta);
            actualizarKPIsDOM(data.kpis);
            marcarInputGuardado(inputEl);
            mostrarToast(data.message, 'success');
        } else {
            inputEl.value = inputEl.dataset.prev || '';
            mostrarToast(data.message || 'No se pudo actualizar el campo.', 'error');
        }
    })
    .catch(() => {
        inputEl.value = inputEl.dataset.prev || '';
        mostrarToast('Error de red al guardar el cambio.', 'error');
    });
}

/**
 * Incrementa o disminuye en 1 unidad la cantidad disponible desde los botones (+/-)
 * del stepper en línea y persiste el cambio vía AJAX.
 * @param {number} idHerramienta - ID primario en `tbl_herramientas`.
 * @param {number} delta - Variación (+1 o -1).
 */
function ajustarCantidadRapida(idHerramienta, delta) {
    const input = document.getElementById(`input-cant-${idHerramienta}`);
    if (!input) return;

    const actual = parseInt(input.value, 10) || 0;
    const nueva = Math.max(0, actual + delta);
    input.value = nueva;
    guardarCantidadDirecta(idHerramienta);
}

/**
 * Envía al backend la actualización directa de unidades disponibles para una herramienta.
 * @param {number} idHerramienta - ID primario en `tbl_herramientas`.
 */
function guardarCantidadDirecta(idHerramienta) {
    const input = document.getElementById(`input-cant-${idHerramienta}`);
    if (!input) return;

    const cantidad = Math.max(0, parseInt(input.value, 10) || 0);
    input.value = cantidad;

    fetch(window.HERRAMIENTAS_CONFIG.urlActualizar, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify({
            id_herramienta: idHerramienta,
            cantidad_disponible: cantidad
        })
    })
    .then(res => res.json())
    .then(data => {
        if (data.status === 'success') {
            actualizarFilaDOM(data.herramienta);
            actualizarKPIsDOM(data.kpis);
            marcarInputGuardado(input);
            mostrarToast(data.message, 'success');
        } else {
            mostrarToast(data.message || 'No se pudo actualizar la cantidad.', 'error');
        }
    })
    .catch(() => {
        mostrarToast('Error de red al actualizar la cantidad disponible.', 'error');
    });
}

/**
 * Abre el modal limpio para dar de alta una nueva herramienta en el catálogo.
 */
function abrirModalNuevaHerramienta() {
    const modal = document.getElementById('modal-herramienta');
    const titulo = document.getElementById('modal-titulo');

    if (titulo) titulo.textContent = 'Agregar Nueva Herramienta';
    document.getElementById('modal-id-herramienta').value = '';
    document.getElementById('modal-gage-nid').value = '';
    document.getElementById('modal-descripcion').value = '';
    document.getElementById('modal-estado-cal').value = 'Aprobado';
    document.getElementById('modal-ultima-cal').value = '';
    document.getElementById('modal-proxima-cal').value = '';
    document.getElementById('modal-tipo-cal').value = '';
    document.getElementById('modal-condicion').value = 'Calibrado';
    document.getElementById('modal-cantidad').value = '1';

    if (modal) {
        modal.classList.remove('oculto');
        document.getElementById('modal-gage-nid').focus();
    }
}

/**
 * Abre el modal precargado con los valores actuales de la fila seleccionada.
 * @param {number} idHerramienta - ID primario de la herramienta.
 */
function abrirModalEditarHerramienta(idHerramienta) {
    const modal = document.getElementById('modal-herramienta');
    const titulo = document.getElementById('modal-titulo');

    const elGageNid = document.getElementById(`gage-nid-${idHerramienta}`);
    const textoGage = elGageNid ? elGageNid.textContent.trim() : '';
    const gageNidActual = textoGage.startsWith('#') ? '' : textoGage;

    if (titulo) {
        titulo.textContent = gageNidActual
            ? `Editar Herramienta (${gageNidActual})`
            : `Editar Herramienta #${idHerramienta}`;
    }

    document.getElementById('modal-id-herramienta').value = idHerramienta;
    document.getElementById('modal-gage-nid').value = gageNidActual;
    document.getElementById('modal-descripcion').value = document.getElementById(`input-desc-${idHerramienta}`)?.value || '';
    document.getElementById('modal-estado-cal').value = document.getElementById(`input-estado-cal-${idHerramienta}`)?.value || '';
    document.getElementById('modal-ultima-cal').value = document.getElementById(`input-ultima-cal-${idHerramienta}`)?.value || '';
    document.getElementById('modal-proxima-cal').value = document.getElementById(`input-proxima-cal-${idHerramienta}`)?.value || '';
    document.getElementById('modal-tipo-cal').value = document.getElementById(`input-tipo-cal-${idHerramienta}`)?.value || '';
    document.getElementById('modal-condicion').value = document.getElementById(`input-condicion-${idHerramienta}`)?.value || '';
    const elFila = document.getElementById(`fila-herramienta-${idHerramienta}`);
    document.getElementById('modal-cantidad').value = document.getElementById(`input-cant-${idHerramienta}`)?.value || elFila?.dataset?.cantidad || '1';

    if (modal) {
        modal.classList.remove('oculto');
        document.getElementById('modal-descripcion').focus();
    }
}

/**
 * Oculta el modal de creación/edición de herramienta.
 */
function cerrarModalHerramienta() {
    const modal = document.getElementById('modal-herramienta');
    if (modal) modal.classList.add('oculto');
}

/**
 * Procesa el envío del formulario modal (creación o edición según exista ID).
 * @param {Event} event - Evento submit del formulario.
 */
function guardarModalHerramienta(event) {
    if (event) event.preventDefault();

    const btnSubmit = document.getElementById('btn-submit-modal');
    const idHerramienta = document.getElementById('modal-id-herramienta').value.trim();
    const gageNid = document.getElementById('modal-gage-nid').value.trim();
    const descripcion = document.getElementById('modal-descripcion').value.trim().toUpperCase();
    const estadoCal = document.getElementById('modal-estado-cal').value.trim();
    const ultimaCal = document.getElementById('modal-ultima-cal').value.trim();
    const proximaCal = document.getElementById('modal-proxima-cal').value.trim();
    const tipoCal = document.getElementById('modal-tipo-cal').value.trim();
    const condicion = document.getElementById('modal-condicion').value.trim();
    const cantidad = Math.max(0, parseInt(document.getElementById('modal-cantidad').value, 10) || 0);

    if (!descripcion) {
        mostrarToast('Ingrese el nombre o descripción de la herramienta.', 'error');
        return;
    }

    const esEdicion = Boolean(idHerramienta);
    const url = esEdicion
        ? window.HERRAMIENTAS_CONFIG.urlActualizar
        : window.HERRAMIENTAS_CONFIG.urlAgregar;

    const payload = {
        gage_nid: gageNid,
        descripcion: descripcion,
        estado_cal: estadoCal,
        ultima_cal: ultimaCal,
        proxima_cal: proximaCal,
        tipo_cal: tipoCal,
        condicion: condicion,
        cantidad_disponible: cantidad,
    };
    if (esEdicion) {
        payload.id_herramienta = parseInt(idHerramienta, 10);
    }

    if (btnSubmit) btnSubmit.disabled = true;

    fetch(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if (btnSubmit) btnSubmit.disabled = false;
        if (data.status === 'success') {
            cerrarModalHerramienta();
            mostrarToast(data.message, 'success');
            if (esEdicion && data.herramienta) {
                actualizarFilaDOM(data.herramienta);
                actualizarKPIsDOM(data.kpis);
            } else {
                setTimeout(() => window.location.reload(), 650);
            }
        } else {
            mostrarToast(data.message || 'Error al guardar la herramienta.', 'error');
        }
    })
    .catch(() => {
        if (btnSubmit) btnSubmit.disabled = false;
        mostrarToast('Error de conexión con el servidor.', 'error');
    });
}

/**
 * Solicita confirmación al usuario y elimina una herramienta del catálogo vía AJAX.
 * @param {number} idHerramienta - ID primario de la herramienta.
 */
function confirmarEliminarHerramienta(idHerramienta) {
    const elGageNid = document.getElementById(`gage-nid-${idHerramienta}`);
    const elDesc = document.getElementById(`input-desc-${idHerramienta}`);
    const nombreHerramienta = (elGageNid ? elGageNid.textContent.trim() : `#${idHerramienta}`)
        + (elDesc && elDesc.value ? ` — ${elDesc.value.trim()}` : '');

    if (!confirm(`¿Está seguro de que desea eliminar la herramienta "${nombreHerramienta}" del catálogo de Inspección Recibos?`)) {
        return;
    }

    fetch(window.HERRAMIENTAS_CONFIG.urlEliminar, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify({ id_herramienta: idHerramienta })
    })
    .then(res => res.json())
    .then(data => {
        if (data.status === 'success') {
            const fila = document.getElementById(`fila-herramienta-${idHerramienta}`);
            if (fila) fila.remove();
            actualizarKPIsDOM(data.kpis);
            mostrarToast(data.message, 'success');
        } else {
            mostrarToast(data.message || 'No se pudo eliminar la herramienta.', 'error');
        }
    })
    .catch(() => {
        mostrarToast('Error de red al intentar eliminar la herramienta.', 'error');
    });
}
