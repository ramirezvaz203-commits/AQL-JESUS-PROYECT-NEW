/**
 * ==============================================================================
 * NIDEC AQL - LÓGICA FRONTEND DE RECEPCIÓN E IMPORTACIÓN DE ALMACÉN
 * - Previene doble submit en subida de Excel.
 * - Manejo de Drag & Drop y previsualización de archivo.
 * - Edición Inline en tiempo real con Fetch AJAX (Enter o Blur).
 * - Control interactivo de Prioridad (Urgente / Normal) y Tipo (Reynosa / Embraco).
 * - Protección del número de Item (No editable).
 * - Notificaciones Toast dinámicas (Verde institucional Nidec).
 * ==============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    initDobleSubmitPrevention();
    initFileSelectorFeedback();
    initInlineEditing();
});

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

        // Bloqueo inmediato del botón
        btnImportar.disabled = true;
        btnImportar.innerHTML = '<span class="spinner-btn"></span> Procesando archivo Excel e inyectando datos...';
        btnImportar.style.opacity = '0.75';
        btnImportar.style.cursor = 'not-allowed';
    });
}

/**
 * Muestra el nombre y peso del archivo seleccionado en el dropzone.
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
        // Al entrar al input, guardamos el valor original de referencia
        input.addEventListener('focus', function () {
            this.dataset.original = this.value.trim();
        });

        // Al presionar Enter, forzamos el guardado quitando el foco
        input.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                this.blur();
            } else if (e.key === 'Escape') {
                // Revertir en Escape
                if (this.dataset.original !== undefined) {
                    this.value = this.dataset.original;
                }
                this.blur();
            }
        });

        // Al salir de la celda (blur), si el valor cambió, enviamos por AJAX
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
            // Actualizar apariencia visual inmediata
            actualizarClasePrioridad(this);
            // Enviar petición AJAX
            enviarActualizacionAjax(this, apiUrl);
        });
    });

    // 3. Manejo de selects de Tipo / Planta (10 = Reynosa / 20 = Embraco Monterrey)
    const selectsTipo = tabla.querySelectorAll('.select-tipo-inline');
    selectsTipo.forEach(select => {
        select.dataset.original = select.value;
        select.addEventListener('change', function () {
            // Actualizar apariencia visual inmediata
            actualizarClaseTipo(this);
            // Enviar petición AJAX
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
    const fila = elemento.closest('tr');
    const celdaEstado = fila ? fila.querySelector('.status-sync-cell') : null;
    const dot = celdaEstado ? celdaEstado.querySelector('.status-dot') : null;
    const textoEstado = celdaEstado ? celdaEstado.querySelector('.status-text') : null;

    // Estado visual: Guardando...
    elemento.classList.add('guardando');
    elemento.classList.remove('guardado-exito', 'guardado-error');
    if (dot) dot.classList.add('guardando');
    if (textoEstado) textoEstado.textContent = 'Guardando...';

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
        if (dot) dot.classList.remove('guardando');

        if (res.ok && res.data.status === 'success') {
            // Éxito: actualizamos el valor original de referencia
            elemento.dataset.original = res.data.valor !== undefined ? res.data.valor : valor;
            if (elemento.tagName.toLowerCase() === 'input') {
                elemento.value = res.data.valor !== undefined ? res.data.valor : valor;
            }

            elemento.classList.add('guardado-exito');
            setTimeout(() => elemento.classList.remove('guardado-exito'), 1500);

            if (textoEstado) textoEstado.textContent = 'Sincronizado';

            // REQUISITO: Notificación tipo "Toast" verde de éxito
            mostrarToast(res.data.mensaje || `Campo ${campo} actualizado con éxito.`, 'success');
        } else {
            // Error devuelto por la lógica del servidor
            manejarErrorActualizacion(elemento, res.data.mensaje || 'No se pudo guardar el cambio.', textoEstado);
        }
    })
    .catch(error => {
        elemento.classList.remove('guardando');
        if (dot) dot.classList.remove('guardando');
        manejarErrorActualizacion(elemento, 'No se pudo conectar con el sistema. Intente nuevamente.', textoEstado);
        console.error('Error de red:', error);
    });
}

/**
 * Revierte el valor original y notifica el error en caso de falla.
 */
function manejarErrorActualizacion(elemento, mensajeError, textoEstado) {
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

    if (textoEstado) textoEstado.textContent = 'Error';
    mostrarToast(mensajeError, 'error');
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

    // Cerrar al dar clic en la cruz
    const btnCerrar = toast.querySelector('.toast-cerrar');
    btnCerrar.addEventListener('click', () => descartarToast(toast));

    container.appendChild(toast);

    // Auto-cierre tras 3.2 segundos
    setTimeout(() => {
        descartarToast(toast);
    }, 3200);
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
