/**
 * ============================================================================
 * LÓGICA FRONTEND: MÓDULO DE HERRAMIENTAS DISPONIBLES (INSPECCIÓN RECIBOS)
 * Permite agregar nuevas herramientas, personalizar su descripción y ajustar
 * en tiempo real la cantidad disponible en el área de Inspección Recibos.
 * ============================================================================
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

function actualizarFilaDOM(herramienta) {
    if (!herramienta) return;
    const id = herramienta.id_herramienta;
    const cant = parseInt(herramienta.cantidad_disponible, 10) || 0;

    const elNombre = document.getElementById(`nombre-${id}`);
    if (elNombre && herramienta.descripcion) {
        elNombre.textContent = herramienta.descripcion;
    }

    const elInput = document.getElementById(`input-cant-${id}`);
    if (elInput) {
        elInput.value = cant;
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

function ajustarCantidadRapida(idHerramienta, delta) {
    const input = document.getElementById(`input-cant-${idHerramienta}`);
    if (!input) return;

    const actual = parseInt(input.value, 10) || 0;
    const nueva = Math.max(0, actual + delta);
    input.value = nueva;
    guardarCantidadDirecta(idHerramienta);
}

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
            mostrarToast(data.message, 'success');
        } else {
            mostrarToast(data.message || 'No se pudo actualizar la cantidad.', 'error');
        }
    })
    .catch(() => {
        mostrarToast('Error de red al actualizar la cantidad disponible.', 'error');
    });
}

function abrirModalNuevaHerramienta() {
    const modal = document.getElementById('modal-herramienta');
    const titulo = document.getElementById('modal-titulo');
    const inpId = document.getElementById('modal-id-herramienta');
    const inpDesc = document.getElementById('modal-descripcion');
    const inpCant = document.getElementById('modal-cantidad');

    if (titulo) titulo.textContent = 'Agregar Nueva Herramienta';
    if (inpId) inpId.value = '';
    if (inpDesc) inpDesc.value = '';
    if (inpCant) inpCant.value = '1';

    if (modal) {
        modal.classList.remove('oculto');
        if (inpDesc) inpDesc.focus();
    }
}

function abrirModalEditarHerramienta(idHerramienta, descripcionActual, cantidadActual) {
    const modal = document.getElementById('modal-herramienta');
    const titulo = document.getElementById('modal-titulo');
    const inpId = document.getElementById('modal-id-herramienta');
    const inpDesc = document.getElementById('modal-descripcion');
    const inpCant = document.getElementById('modal-cantidad');

    const elNombre = document.getElementById(`nombre-${idHerramienta}`);
    const elInputCant = document.getElementById(`input-cant-${idHerramienta}`);

    if (titulo) titulo.textContent = `Personalizar Herramienta #${idHerramienta}`;
    if (inpId) inpId.value = idHerramienta;
    if (inpDesc) inpDesc.value = elNombre ? elNombre.textContent.trim() : descripcionActual;
    if (inpCant) inpCant.value = elInputCant ? elInputCant.value : cantidadActual;

    if (modal) {
        modal.classList.remove('oculto');
        if (inpDesc) inpDesc.focus();
    }
}

function cerrarModalHerramienta() {
    const modal = document.getElementById('modal-herramienta');
    if (modal) modal.classList.add('oculto');
}

function guardarModalHerramienta(event) {
    if (event) event.preventDefault();

    const inpId = document.getElementById('modal-id-herramienta');
    const inpDesc = document.getElementById('modal-descripcion');
    const inpCant = document.getElementById('modal-cantidad');
    const btnSubmit = document.getElementById('btn-submit-modal');

    const idHerramienta = inpId ? inpId.value.trim() : '';
    const descripcion = inpDesc ? inpDesc.value.trim().toUpperCase() : '';
    const cantidad = inpCant ? Math.max(0, parseInt(inpCant.value, 10) || 0) : 1;

    if (!descripcion) {
        mostrarToast('Ingrese el nombre o descripción de la herramienta.', 'error');
        return;
    }

    const esEdicion = Boolean(idHerramienta);
    const url = esEdicion
        ? window.HERRAMIENTAS_CONFIG.urlActualizar
        : window.HERRAMIENTAS_CONFIG.urlAgregar;

    const payload = esEdicion
        ? { id_herramienta: parseInt(idHerramienta, 10), descripcion: descripcion, cantidad_disponible: cantidad }
        : { descripcion: descripcion, cantidad_disponible: cantidad };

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

function confirmarEliminarHerramienta(idHerramienta, nombreHerramienta) {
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
            mostrarToast(data.message, 'success');
            setTimeout(() => window.location.reload(), 650);
        } else {
            mostrarToast(data.message || 'No se pudo eliminar la herramienta.', 'error');
        }
    })
    .catch(() => {
        mostrarToast('Error de red al intentar eliminar la herramienta.', 'error');
    });
}

