document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('form-captura');
    const modal = document.getElementById('modal-confirmacion');
    const btnQuedar = document.getElementById('btn-quedar');
    const btnInspecciones = document.getElementById('btn-inspecciones');

    // 1. Interceptar el evento de Guardar
    form.addEventListener('submit', function(event) {
        event.preventDefault(); // Detiene el guardado real por ahora
        
        // Aquí iría tu lógica futura de guardado (por ejemplo, Fetch/AJAX hacia Django)
        // ...

        // Mostrar el cuadro de diálogo
        modal.style.display = 'flex';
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
});