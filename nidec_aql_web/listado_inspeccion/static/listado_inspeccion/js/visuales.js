/**
 * =============================================================================
 * CONTROLADOR DE VENTANA EMERGENTE / IFRAME DE INSPECCIÓN VISUAL (GO / NO-GO)
 * NIDEC MOTORES REYNOSA - SISTEMA DE CALIDAD AQL C=0
 * =============================================================================
 * Gestiona la evaluación por atributos (pasa / no pasa) pieza por pieza para
 * características visuales, solicitando confirmación explícita ante piezas
 * defectuosas (NO-GO) y sincronizando los contadores de defectos con la
 * estación principal (`window.parent.actualizarContadores`).
 * =============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Extracción de parámetros de configuración enviados por query string al iframe
    const params = new URLSearchParams(window.location.search);
    const idCaract = params.get('id_caract');
    const idPrincipal = params.get('id_principal');
    const totalMuestra = parseInt(params.get('muestra')) || 1;
    const metodo = params.get('metodo') || 'N/A';
    const conteoPrevio = parseInt(params.get('conteo_previo')) || 0;

    // 2. Inicialización visual de etiquetas de la característica
    document.getElementById('lbl-nombre-vis').textContent = params.get('nombre') || '---';
    document.getElementById('lbl-total-vis').textContent = totalMuestra;
    const lblMetodo = document.getElementById('lbl-metodo-vis');
    if (lblMetodo) lblMetodo.textContent = metodo;

    const lblActual = document.getElementById('lbl-actual-vis');
    if (lblActual) lblActual.textContent = conteoPrevio;

    const urlEvaluar = document.getElementById('url-evaluar').value;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    let conteo = conteoPrevio;

    /**
     * Registra la evaluación de una pieza individual como conforme ('bueno')
     * o no conforme ('malo') y actualiza el avance de la muestra visual.
     * @param {boolean} esConforme - true para GO (Conforme), false para NO-GO (Defecto)
     */
    function procesarPieza(esConforme) {
        if (!esConforme) {
            const confirmacion = confirm(
                `⚠️ ADVERTENCIA: Está a punto de registrar un defecto visual.\n\n` +
                `¿Confirma que la pieza es defectuosa?\n\n` +
                `- Clic en Aceptar para registrar el defecto y rechazar el lote.\n` +
                `- Clic en Cancelar para corregir.`
            );

            if (!confirmacion) {
                return; // Se detiene el proceso, no se guarda nada
            }
        }
        document.getElementById('btn-go').disabled = true;
        document.getElementById('btn-nogo').disabled = true;

        const valorCapturado = esConforme ? 'bueno' : 'malo';

        const formData = new FormData();
        formData.append('caracteristica_id', idCaract);
        formData.append('id_principal', idPrincipal);
        formData.append('valor_capturado', valorCapturado);
        formData.append('pieza_num', conteo + 1);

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
                document.getElementById('btn-go').disabled = false;
                document.getElementById('btn-nogo').disabled = false;

                if (data.status === 'success') {
                    if (data.resultado === 'rechazada') {
                        alert("Característica visual rechazada (NO GO).");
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

                    if (conteo >= totalMuestra) {
                        alert("Muestra visual completada para esta característica.");
                        if (window.parent.cerrarPanel) window.parent.cerrarPanel();
                    }
                } else {
                    alert("No fue posible evaluar la pieza. Intente nuevamente.");
                }
            })
            .catch(error => {
                document.getElementById('btn-go').disabled = false;
                document.getElementById('btn-nogo').disabled = false;
                console.error('Error:', error);
                alert("No se pudo registrar la evaluación. Intente nuevamente.");
            });
    }

    document.getElementById('btn-go').addEventListener('click', () => procesarPieza(true));
    document.getElementById('btn-nogo').addEventListener('click', () => procesarPieza(false));
});
