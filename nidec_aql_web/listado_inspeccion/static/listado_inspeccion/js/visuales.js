document.addEventListener('DOMContentLoaded', function () {
    const params = new URLSearchParams(window.location.search);
    const idCaract = params.get('id_caract');
    const idPrincipal = params.get('id_principal');
    const totalMuestra = parseInt(params.get('muestra')) || 1;
    const metodo = params.get('metodo') || 'N/A';

    document.getElementById('lbl-nombre-vis').textContent = params.get('nombre') || '---';
    document.getElementById('lbl-total-vis').textContent = totalMuestra;
    const lblMetodo = document.getElementById('lbl-metodo-vis');
    if (lblMetodo) lblMetodo.textContent = metodo;

    const lblActual = document.getElementById('lbl-actual-vis');

    const urlEvaluar = document.getElementById('url-evaluar').value;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    let conteo = 0;

    function procesarPieza(esConforme) {
        if (!esConforme) {
            const confirmacion = confirm(`⚠️ ADVERTENCIA: Está a punto de registrar un defecto visual .\n\n¿Confirma que la pieza es defectuosa?\n\n- Clic en Aceptar para registrar el defecto y rechazar el lote.\n- Clic en Cancelar para corregir.`);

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

                    if (window.parent.actualizarContadores) {
                        window.parent.actualizarContadores(data.malos_medibles, data.malos_visuales);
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