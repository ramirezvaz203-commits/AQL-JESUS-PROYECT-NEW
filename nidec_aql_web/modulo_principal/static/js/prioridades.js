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
    
});