/**
 * =============================================================================
 * CONTROLADOR INTERACTIVO DEL LISTADO DE MATERIALES EN ALMACÉN
 * NIDEC MOTORES REYNOSA - SISTEMA DE CALIDAD AQL C=0
 * =============================================================================
 * Gestiona la verificación y activación de lotes en la pantalla de Listado:
 * - Valida que la cantidad física confirmada por el auditor coincida con la
 *   cantidad registrada en el recibo de almacén.
 * - Envía el formulario vía AJAX (`POST`) a `listado_view` para persistir el
 *   lote en `ColaInspeccion`, removiendo la fila en tiempo real del DOM.
 * - Ofrece navegación directa hacia la Cola de Prioridades o permanencia en
 *   el listado.
 * =============================================================================
 */

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('form-captura');
    const modal = document.getElementById('modal-confirmacion');
    const modalAlerta = document.getElementById('modal-alerta-cantidad');
    const btnCerrarAlerta = document.getElementById('btn-cerrar-alerta');
    const btnQuedar = document.getElementById('btn-quedar');
    const btnInspecciones = document.getElementById('btn-inspecciones');

    // 1. Interceptar el envío del formulario de confirmación de material
    form.addEventListener('submit', function(event) {
        event.preventDefault(); // Detiene el envío tradicional

        const qtyOriginal = document.getElementById('qty_original').value;
        const qtyCapturada = document.querySelector('[name=cantidad_auditor]').value;

        // Validación: Si la cantidad capturada no coincide con la original, mostrar alerta y no enviar
        if (Number(qtyCapturada) !== Number(qtyOriginal)) {
            modalAlerta.style.display = 'flex';
            return;
        }

        // A. Empaquetar todos los datos del formulario (fecha, cantidad, item_id y token CSRF)
        const formData = new FormData(form);
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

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
                // Remover inmediatamente la fila del listado visual para reflejar su paso a la cola
                const idAuditado = data.item_id || (form.querySelector('[name=item_id]') ? form.querySelector('[name=item_id]').value : '');
                if (idAuditado) {
                    const filaItem = document.querySelector(`.fila-item[data-id="${idAuditado}"]`);
                    if (filaItem) {
                        filaItem.remove();
                    }
                    const tbody = document.querySelector('.tabla-listado tbody');
                    if (tbody && tbody.querySelectorAll('.fila-item').length === 0) {
                        tbody.innerHTML = '<tr><td colspan="3" style="padding: 20px; color: #666;">No hay registros pendientes.</td></tr>';
                    }
                }
                modal.style.display = 'flex';
            }
        })
        .catch(error => {
            alert("Hubo un error al guardar.");
            console.error(error);
        });
    });

    btnCerrarAlerta.addEventListener('click', function() {
        modalAlerta.style.display = 'none';
    });

    // 2. Acción para permanecer en el Listado de Almacén
    btnQuedar.addEventListener('click', function() {
        const urlListado = this.getAttribute('data-url');
        window.location.href = urlListado;
    });

    // 3. Acción para dirigirse a la Cola de Prioridades e Inspección
    btnInspecciones.addEventListener('click', function() {
        const urlInspecciones = this.getAttribute('data-url');
        window.location.href = urlInspecciones;
    });

    // 4. Si el navegador regresa mediante caché bfcache (botón Atrás), forzar recarga fresca
    window.addEventListener('pageshow', function(event) {
        if (event.persisted) {
            window.location.reload();
        }
    });
});
