document.addEventListener('DOMContentLoaded', function() {
    
    // Esta función está expuesta de forma global para que el HTML pueda usarla en el onclick
    window.cargarRegistro = function(idPrincipal, itemNum) {
        
        // Atrapa los recuadros blancos por su ID y les inyecta el valor al instante
        const cajaId = document.getElementById('caja_id');
        const cajaItem = document.getElementById('caja_item');
        
        if (cajaId && cajaItem) {
            cajaId.value = idPrincipal;
            cajaItem.value = itemNum;
        }
    };

    // NUEVA LÓGICA: Acción del botón Inspeccionar
    const btnInspeccionar = document.getElementById('btn_inspeccionar');
    const cajaId = document.getElementById('caja_id');

    if (btnInspeccionar) {
        btnInspeccionar.addEventListener('click', function() {
            const idSeleccionado = cajaId.value.trim();

            if (idSeleccionado) {
                // Extrae la ruta de Django y cambia el comodín '/0/' por el ID real
                let urlBase = this.getAttribute('data-url-base');
                let urlDestino = urlBase.replace('/0/', '/' + idSeleccionado + '/');
                
                // Ejecuta la redirección hacia inspeccion.html
                window.location.href = urlDestino;
            } else {
                // Candado de seguridad si intentan avanzar sin seleccionar un ítem
                alert("Por favor, seleccione un registro de la tabla inferior dando doble clic antes de iniciar la inspección.");
            }
        });
    }
});
    
