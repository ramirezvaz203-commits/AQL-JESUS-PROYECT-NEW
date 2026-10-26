document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('form-captura');
    const modal = document.getElementById('modal-confirmacion');
    const modalAlerta = document.getElementById('modal-alerta-cantidad');
    const btnCerrarAlerta = document.getElementById('btn-cerrar-alerta');
    const btnQuedar = document.getElementById('btn-quedar');
    const btnInspecciones = document.getElementById('btn-inspecciones');

    // 1. Interceptar el evento de Guardar
    form.addEventListener('submit', function(event) 
    {

        event.preventDefault(); // Detiene el guardado real por ahora

        const qtyOriginal = document.getElementById('qty_original').value;
        const qtyCapturada = document.querySelector('[name=cantidad_auditor]').value;


        // Validación: Si la cantidad capturada no coincide con la original, mostrar alerta y no enviar
        if (Number(qtyCapturada) !== Number(qtyOriginal)) {
            modalAlerta.style.display = 'flex';
            return; // Salir de la función sin enviar el formulario
        }
        

// A. Empaquetar automáticamente todos los datos del formulario 
        // (Esto incluye la fecha, cantidad y el token de seguridad CSRF)
        const formData = new FormData(form);

        // Extraemos el token de seguridad que Django inyectó en el HTML
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        // B. Enviar los datos a Django sin recargar la página (AJAX)
        // form.action lee la URL que le pusiste a tu etiqueta form (ej. '{% url 'listado:inicio' %}')
        fetch(form.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest', // Le dice a Django que es una petición silenciosa
                'X-CSRFToken': csrfToken // Incluye el token de seguridad para que Django acepte la petición
            }

        })
        .then(response => response.json())
        .then(data => {
            if(data.status === 'success') {
                // Si Django guardó todo bien, mostramos el modal de éxito
                // Remover inmediatamente la fila del listado visual para que desaparezca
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
    
    // 2. Acción para quedarse en la página
    btnQuedar.addEventListener('click', function() {
        // Lee la URL del atributo data-url del botón y redirige
        const urlListado = this.getAttribute('data-url');
        window.location.href = urlListado;
    });

    // 3. Acción para ir al submodulo Inspecciones
    btnInspecciones.addEventListener('click', function() {
        // Lee la URL del atributo data-url y redirige
        const urlInspecciones = this.getAttribute('data-url');
        window.location.href = urlInspecciones;
    });

    // 4. Si el navegador regresa mediante caché (botón Atrás), forzar recarga fresca
    window.addEventListener('pageshow', function(event) {
        if (event.persisted) {
            window.location.reload();
        }
    });


});