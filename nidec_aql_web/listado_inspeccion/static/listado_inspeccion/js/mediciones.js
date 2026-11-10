/**
 * =============================================================================
 * CONTROLADOR DE VENTANA EMERGENTE / IFRAME DE MEDICIONES DIMENSIONALES
 * NIDEC MOTORES REYNOSA - SISTEMA DE CALIDAD AQL C=0
 * =============================================================================
 * Gestiona la captura pieza por pieza de características dimensionales
 * (Medibles), validando en cliente y servidor los límites de tolerancia
 * (mínimo y máximo), aplicando un candado preventivo anti-error de captura
 * antes de rechazar una lectura y sincronizando los contadores de la estación
 * principal (`window.parent.actualizarContadores`).
 * =============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Extracción de parámetros de configuración enviados por query string al iframe
    const params = new URLSearchParams(window.location.search);
    const idCaract = params.get('id_caract');
    const idPrincipal = params.get('id_principal');
    const nombre = params.get('nombre') || '---';
    const minVal = parseFloat(params.get('min'));
    const maxVal = parseFloat(params.get('max'));
    const totalMuestra = parseInt(params.get('muestra')) || 1;
    const metodo = params.get('metodo') || 'N/A';
    const conteoPrevio = parseInt(params.get('conteo_previo')) || 0;

    // 2. Inicialización visual de etiquetas e indicadores de tolerancia
    document.getElementById('lbl-nombre').textContent = nombre;
    document.getElementById('val-min').value = isNaN(minVal) ? 'N/A' : minVal;
    document.getElementById('val-max').value = isNaN(maxVal) ? 'N/A' : maxVal;
    document.getElementById('lbl-total').textContent = totalMuestra;
    const lblMetodo = document.getElementById('lbl-metodo');
    if (lblMetodo) lblMetodo.textContent = metodo;

    const inputLectura = document.getElementById('input-lectura');
    const btnContinuar = document.getElementById('btn-continuar');
    const lblActual = document.getElementById('lbl-actual');
    if (lblActual) lblActual.textContent = conteoPrevio;

    // Capturamos la URL y el Token CSRF de seguridad inyectados en el HTML
    const urlEvaluar = document.getElementById('url-evaluar').value;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    let conteo = conteoPrevio;

    /**
     * Evalúa la lectura dimensional ingresada contra las cotas mínima y máxima,
     * solicita confirmación en caso de estar fuera de especificación y envía
     * el resultado al backend (`evaluar_medicion_ajax`).
     */
    function procesarLectura() {
        const lectura = parseFloat(inputLectura.value);
        if (isNaN(lectura)) {
            alert("Ingrese un valor numérico.");
            return;
        }

        let esMalo = false;
        if (!isNaN(minVal) && lectura < (minVal - 1e-9)) esMalo = true;
        if (!isNaN(maxVal) && lectura > (maxVal + 1e-9)) esMalo = true;

        // Candado preventivo anti-error de dedo cuando la lectura cae fuera de tolerancia
        if (esMalo) {
            const confirmacion = confirm(
                `⚠️ ADVERTENCIA: La lectura ${lectura} está fuera de la conformidad.\n\n` +
                `¿Confirmas esta medida?\n\n` +
                `- Clic en Aceptar para registrar el defecto y rechazar el lote.\n` +
                `- Clic en Cancelar para borrar y volver a medir.`
            );

            if (!confirmacion) {
                inputLectura.value = '';
                inputLectura.focus();
                return;
            }
        }

        btnContinuar.disabled = true; // Bloquea el botón para evitar doble envío

        const formData = new FormData();
        formData.append('caracteristica_id', idCaract);
        formData.append('id_principal', idPrincipal);
        formData.append('valor_capturado', lectura);
        formData.append('pieza_num', conteo + 1);

        // Envío asíncrono a evaluar_medicion_ajax
        fetch(urlEvaluar, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken
            }
        })
            .then(response => response.json())
            .then(data => {
                btnContinuar.disabled = false;

                if (data.status === 'success') {
                    if (data.resultado === 'rechazada') {
                        alert("Lectura rechazada: Fuera de tolerancia.");
                    }

                    if (window.parent) {
                        if (typeof window.parent.actualizarContadores === 'function') {
                            window.parent.actualizarContadores(data.malos_medibles, data.malos_visuales);
                        }

                        // Registrar y renderizar fila en la tabla de piezas en vivo
                        if (data.lectura) {
                            if (typeof window.parent.registrarLecturaEnTabla === 'function') {
                                try {
                                    window.parent.registrarLecturaEnTabla(data.lectura);
                                } catch (err) {
                                    console.warn("Error en registrarLecturaEnTabla:", err);
                                }
                            }
                            // Notificación adicional vía postMessage por máxima compatibilidad
                            window.parent.postMessage({ tipo: 'REGISTRAR_LECTURA', lectura: data.lectura }, '*');
                        }
                    }

                    conteo++;
                    lblActual.textContent = conteo;
                    inputLectura.value = '';
                    inputLectura.focus();

                    if (conteo >= totalMuestra) {
                        alert("Muestra medible completada para esta característica.");
                        if (window.parent.cerrarPanel) window.parent.cerrarPanel();
                    }
                } else {
                    alert("No fue posible evaluar la medición. Verifique los datos o intente nuevamente.");
                }
            })
            .catch(error => {
                btnContinuar.disabled = false;
                console.error('Error:', error);
                alert("No se pudo registrar la lectura. Intente nuevamente.");
            });
    }

    btnContinuar.addEventListener('click', procesarLectura);
    inputLectura.addEventListener('keypress', function (e) {
        if (e.key === 'Enter') procesarLectura();
    });
});
