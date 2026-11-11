/**
 * =============================================================================
 * CONTROLADOR INTERACTIVO DEL LISTADO DE MATERIALES EN ALMACÉN
 * NIDEC MOTORES REYNOSA - SISTEMA DE CALIDAD AQL C=0
 * =============================================================================
 * Gestiona la verificación y activación de lotes en la pantalla de Listado:
 * - Valida que la cantidad física confirmada por el auditor coincida con la
 *   cantidad registrada en el recibo de almacén.
 * - Envía el formulario vía AJAX (`POST`) a `listado_view` para persistir el
 *   lote en `ColaInspeccion`.
 * - Redirige automáticamente a la Cola de Prioridades e Inspección para evitar
 *   que el auditor permanezca seleccionando o confirmando otros lotes.
 * =============================================================================
 */

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('form-captura');
    const modalAlerta = document.getElementById('modal-alerta-cantidad');
    const btnCerrarAlerta = document.getElementById('btn-cerrar-alerta');
    const btnGuardar = form ? form.querySelector('.btn-guardar') : null;

    if (!form) return;

    // 1. Interceptar el envío del formulario de confirmación de material
    form.addEventListener('submit', function(event) {
        event.preventDefault(); // Detiene el envío tradicional

        const qtyOriginalEl = document.getElementById('qty_original');
        const qtyOriginal = qtyOriginalEl ? qtyOriginalEl.value : '';
        const qtyCapturadaInput = document.querySelector('[name=cantidad_auditor]');
        const qtyCapturada = qtyCapturadaInput ? qtyCapturadaInput.value : '';

        // Validación: Si la cantidad capturada no coincide con la original, mostrar alerta y no enviar
        if (Number(qtyCapturada) !== Number(qtyOriginal)) {
            if (modalAlerta) {
                modalAlerta.style.display = 'flex';
            } else {
                alert('Las cantidades no coinciden, por favor verifique.');
            }
            return;
        }

        // Deshabilitar botón para prevenir envíos duplicados
        if (btnGuardar) {
            btnGuardar.disabled = true;
            btnGuardar.textContent = 'Guardando...';
        }

        // A. Empaquetar todos los datos del formulario (fecha, cantidad, item_id y token CSRF)
        const formData = new FormData(form);
        const csrfTokenEl = document.querySelector('[name=csrfmiddlewaretoken]');
        const csrfToken = csrfTokenEl ? csrfTokenEl.value : '';

        // B. Enviar los datos a Django vía AJAX sin recargar la página
        fetch(form.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                // Redirigir automáticamente a Cola de Inspección y Prioridades
                const urlDestino = data.redirect_url || form.dataset.urlPrioridades || '/listado-inspeccion/prioridades/';
                window.location.href = urlDestino;
            } else {
                alert(data.mensaje || data.message || "Hubo un error al guardar.");
                if (btnGuardar) {
                    btnGuardar.disabled = false;
                    btnGuardar.textContent = 'Guardar';
                }
            }
        })
        .catch(error => {
            alert("Hubo un error al guardar.");
            console.error(error);
            if (btnGuardar) {
                btnGuardar.disabled = false;
                btnGuardar.textContent = 'Guardar';
            }
        });
    });

    if (btnCerrarAlerta && modalAlerta) {
        btnCerrarAlerta.addEventListener('click', function() {
            modalAlerta.style.display = 'none';
        });
    }

    // 2. Si el navegador regresa mediante caché bfcache (botón Atrás), forzar recarga fresca
    window.addEventListener('pageshow', function(event) {
        if (event.persisted) {
            window.location.reload();
        }
    });
});
