document.addEventListener('DOMContentLoaded', function () {
    // 1. Capturamos los elementos de entrada y botones
    const inputLote = document.getElementById('no_lote');
    const selectUom = document.getElementById('tipo_uom');
    const btnIniciar = document.getElementById('btn-iniciar-verificacion');

    // 2. Capturamos los contenedores y los Iframes
    const listaCaracteristicas = document.getElementById('lista-caracteristicas');
    const contenedorLista = document.getElementById('contenedor-lista');
    const iframeMedicion = document.getElementById('iframe-medicion');
    const iframeVisual = document.getElementById('iframe-visual');

    // 3. Capturamos los contadores de defectos y el ID de la base de datos
    const spanMedibles = document.getElementById('malos-medibles');
    const spanVisuales = document.getElementById('malos-visuales');
    const hiddenIdPrincipal = document.getElementById('id_principal');

    let caractSeleccionada = null;

    // --- PASO 1: EL CANDADO DE SEGURIDAD ---
    function validarCandado() {
        if (inputLote && inputLote.value.trim() !== '' &&
            selectUom && selectUom.value !== '' &&
            caractSeleccionada !== null) {
            btnIniciar.disabled = false;
            btnIniciar.classList.add('activo');
        } else {
            btnIniciar.disabled = true;
            btnIniciar.classList.remove('activo');
        }
    }

    if (inputLote) inputLote.addEventListener('input', validarCandado);
    if (selectUom) selectUom.addEventListener('change', validarCandado);

    // --- BOTÓN DE DIBUJO (ABRIR PDF) ---
    const btnDibujo = document.getElementById('btn-dibujo');
    if (btnDibujo) {
        btnDibujo.addEventListener('click', function () {
            const urlBuscar = document.getElementById('url_buscar_dibujo') ? document.getElementById('url_buscar_dibujo').value : '';
            const numParte = btnDibujo.dataset.numParte || '';

            if (!urlBuscar || !numParte) {
                alert("No se pudo identificar el numero de parte");
                return;
            }

            const textoOriginal = btnDibujo.textContent;
            btnDibujo.disabled = true;
            btnDibujo.textContent = "Buscando...";

            fetch(`${urlBuscar}?num_parte=${encodeURIComponent(numParte)}`)
                .then(response => response.json())
                .then(data => {
                    if (data.status === 'success' && data.url) {
                        window.open(data.url, '_blank');
                    } else {
                        alert(data.message || "No se pudo identificar el numero de parte");
                    }
                })
                .catch(err => {
                    console.error("Error al buscar el dibujo:", err);
                    alert("No se pudo identificar el numero de parte");
                })
                .finally(() => {
                    btnDibujo.disabled = false;
                    btnDibujo.textContent = textoOriginal;
                });
        });
    }

    // --- PASO 2: SELECCIONAR CARACTERÍSTICA DE LA LISTA ---
    if (listaCaracteristicas) {
        listaCaracteristicas.addEventListener('click', function (e) {
            const item = e.target.closest('.item-caracteristica');
            if (item) {
                // Quitar fondo verde al anterior y ponérselo al actual
                document.querySelectorAll('.item-caracteristica').forEach(el => el.classList.remove('seleccionado'));
                item.classList.add('seleccionado');

                // Extraer los datos guardados en el HTML
                caractSeleccionada = {
                    id: item.dataset.id,
                    nombre: item.dataset.nombre,
                    min: item.dataset.min,
                    max: item.dataset.max,
                    categoria: item.dataset.categoria,
                    metodo: item.dataset.metodo
                };
                validarCandado();
            }
        });
    }

    // --- PASO 3: INICIAR VERIFICACIÓN (CARGAR EL IFRAME CORRECTO) ---
    if (btnIniciar) {
        btnIniciar.addEventListener('click', function () {
            // Ocultamos la lista para dar espacio al Iframe
            if (contenedorLista) contenedorLista.classList.add('oculto');

            const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';

            // NUEVO: Leemos las rutas exactas calculadas por Django desde el HTML
            const urlBaseMedicion = document.getElementById('url_medicion').value;
            const urlBaseVisual = document.getElementById('url_visual').value;

            // EVALUACIÓN: ¿ES MEDIBLE O VISUAL?
            if (caractSeleccionada.categoria === 'MEDIBLE') {
                const muestra = document.getElementById('muestra_medible_val').value || 1;

                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&min=${caractSeleccionada.min}&max=${caractSeleccionada.max}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}`;

                // Concatenamos la ruta dinámica con los parámetros
                iframeMedicion.src = urlBaseMedicion + params;
                iframeMedicion.classList.remove('oculto');

            } else {
                const muestra = document.getElementById('muestra_visual_val') ? document.getElementById('muestra_visual_val').value : 1;

                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}`;

                // Concatenamos la ruta dinámica con los parámetros
                iframeVisual.src = urlBaseVisual + params;
                iframeVisual.classList.remove('oculto');
            }
        });
    }

    // --- PASO 4: FUNCIONES GLOBALES PARA COMUNICARSE CON LOS IFRAMES ---

    // Esta función la ejecutará el Iframe cuando una pieza salga defectuosa
    window.actualizarContadores = function (malosMedibles, malosVisuales) {
        if (spanMedibles) spanMedibles.textContent = malosMedibles;
        if (spanVisuales) spanVisuales.textContent = malosVisuales;
    };

    // Esta función la ejecutará el Iframe cuando termine de medir toda la muestra
    window.cerrarPanel = function () {
        iframeMedicion.classList.add('oculto');
        iframeVisual.classList.add('oculto');
        iframeMedicion.src = 'about:blank';
        iframeVisual.src = 'about:blank';

        if (contenedorLista) contenedorLista.classList.remove('oculto');

        // 1. Marcamos la característica como "evaluada" usando una clase de control
        const itemActivo = document.querySelector('.item-caracteristica.seleccionado');
        if (itemActivo) {
            itemActivo.style.opacity = '0.5';
            itemActivo.style.pointerEvents = 'none';
            itemActivo.classList.remove('seleccionado');
            itemActivo.classList.add('evaluada'); // <--- Clase clave para contar
        }

        caractSeleccionada = null;
        validarCandado();

        // 2. ESCANEO DE CIERRE: ¿Ya evaluó el 100% de la lista?
        const totalCaracteristicas = document.querySelectorAll('.item-caracteristica').length;
        const evaluadasTotales = document.querySelectorAll('.item-caracteristica.evaluada').length;

        if (totalCaracteristicas > 0 && totalCaracteristicas === evaluadasTotales) {
            ejecutarCierreInspeccion();
        }
    };

    // 3. FUNCIÓN DE CIERRE FINAL
    function ejecutarCierreInspeccion() {
        const urlGuardarFinal = "{% url 'modulo_principal:guardar_final' %}"; // Asegúrate de tener este input hidden o pasarlo como variable global
        const idPrincipal = document.getElementById('id_principal').value;
        const urlDictamen = document.getElementById('url_dictamen').value;
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
        const inputLote = document.getElementById('no_lote').value;

        const formData = new FormData();
        formData.append('id_principal', idPrincipal);

        fetch(urlDictamen, {
            method: 'POST',
            body: formData,
            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
        })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    // Llenar datos de la ventana modal
                    document.getElementById('rep-lote').textContent = inputLote;
                    document.getElementById('rep-ppm-med').value = data.malos_medibles;
                    document.getElementById('rep-ppm-vis').value = data.malos_visuales;
                    document.getElementById('rep-totales').value = data.total_defectos;

                    const cartel = document.getElementById('cartel-veredicto');
                    const texto = document.getElementById('texto-veredicto');
                    const camposRechazo = document.getElementById('campos-rechazo');
                    const seccionEtiquetas = document.getElementById('seccion-etiquetas');
                    const btnFinal = document.getElementById('btn-accion-final');
                    const alertaImpresion = document.getElementById('alerta-impresion');

                    btnFinal.disabled = false;
                    btnFinal.classList.add('activo');
                    btnFinal.textContent = 'Guardar y Finalizar';

                    if (alertaImpresion) {
                        alertaImpresion.className = 'alerta-impresion oculto';
                        alertaImpresion.textContent = '';
                    }

                    // Aplicar estilos según dictamen
                    if (data.veredicto === 'RECHAZADO') {
                        cartel.className = 'cartel-estado cartel-rechazado';
                        texto.textContent = 'LOTE RECHAZADO';
                        camposRechazo.classList.remove('oculto');
                        if (seccionEtiquetas) seccionEtiquetas.classList.add('oculto');
                    } else {
                        cartel.className = 'cartel-estado cartel-aceptado';
                        texto.textContent = 'LOTE ACEPTADO';
                        camposRechazo.classList.add('oculto');
                        if (seccionEtiquetas) seccionEtiquetas.classList.remove('oculto');
                    }

                    // Configurar botones de cantidad de etiquetas
                    const cantInput = document.getElementById('cant-etiquetas');
                    const btnRestar = document.getElementById('btn-restar-etiqueta');
                    const btnSumar = document.getElementById('btn-sumar-etiqueta');

                    if (btnRestar && cantInput) {
                        btnRestar.onclick = function () {
                            let val = parseInt(cantInput.value, 10) || 1;
                            if (val > 1) cantInput.value = val - 1;
                        };
                    }
                    if (btnSumar && cantInput) {
                        btnSumar.onclick = function () {
                            let val = parseInt(cantInput.value, 10) || 1;
                            if (val < 99) cantInput.value = val + 1;
                        };
                    }

                    // Configurar botón independiente de Impresión Zebra
                    const btnImprimir = document.getElementById('btn-imprimir-etiqueta');
                    const urlImprimirEl = document.getElementById('url_imprimir_etiqueta');

                    if (btnImprimir && urlImprimirEl) {
                        btnImprimir.onclick = function () {
                            const cantidad = cantInput ? parseInt(cantInput.value, 10) || 1 : 1;
                            const urlImprimir = urlImprimirEl.value;

                            btnImprimir.disabled = true;
                            const textoOriginal = btnImprimir.innerHTML;
                            btnImprimir.innerHTML = '⏳ Enviando...';

                            if (alertaImpresion) {
                                alertaImpresion.className = 'alerta-impresion oculto';
                                alertaImpresion.textContent = '';
                            }

                            const formDataPrint = new FormData();
                            formDataPrint.append('lote', inputLote);
                            formDataPrint.append('cantidad', cantidad);

                            fetch(urlImprimir, {
                                method: 'POST',
                                body: formDataPrint,
                                headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
                            })
                                .then(res => res.json())
                                .then(printData => {
                                    btnImprimir.disabled = false;
                                    btnImprimir.innerHTML = textoOriginal;

                                    if (alertaImpresion) {
                                        alertaImpresion.classList.remove('oculto');
                                        if (printData.status === 'success') {
                                            alertaImpresion.className = 'alerta-impresion exito';
                                            alertaImpresion.textContent = `✔ ${printData.message}`;
                                        } else {
                                            alertaImpresion.className = 'alerta-impresion error';
                                            alertaImpresion.textContent = `✖ ${printData.message}`;
                                        }
                                    }
                                })
                                .catch(err => {
                                    btnImprimir.disabled = false;
                                    btnImprimir.innerHTML = textoOriginal;
                                    if (alertaImpresion) {
                                        alertaImpresion.classList.remove('oculto');
                                        alertaImpresion.className = 'alerta-impresion error';
                                        alertaImpresion.textContent = '✖ Error de comunicación al intentar enviar la impresión.';
                                    }
                                });
                        };
                    }

                    // Botón para Guardar en Base de Datos y Finalizar
                    btnFinal.onclick = function () {
                        btnFinal.disabled = true; // Prevenir doble clic

                        // 1. Preparar datos a guardar
                        const formDataCierre = new FormData();
                        formDataCierre.append('id_principal', idPrincipal);
                        formDataCierre.append('lote', inputLote);
                        formDataCierre.append('estado', data.veredicto);

                        // Si es rechazado, extraemos los textos de las cajas
                        if (data.veredicto === 'RECHAZADO') {
                            formDataCierre.append('num_or', document.getElementById('input-or') ? document.getElementById('input-or').value : '');
                            formDataCierre.append('num_scar', document.getElementById('input-scar') ? document.getElementById('input-scar').value : '');
                            formDataCierre.append('num_desviacion', document.getElementById('input-desviacion') ? document.getElementById('input-desviacion').value : '');
                        }

                        // 2. Enviar a la base de datos para cierre definitivo
                        const urlGuardar = document.getElementById('url_guardar_cierre').value;

                        fetch(urlGuardar, {
                            method: 'POST',
                            body: formDataCierre,
                            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
                        })
                            .then(res => res.json())
                            .then(resData => {
                                if (resData.status === 'success') {
                                    // Redirigir a la página de Historial (tblrec_registros)
                                    window.location.href = resData.url_redireccion;
                                } else {
                                    alert("Error al guardar el registro en la base de datos.");
                                    btnFinal.disabled = false;
                                }
                            })
                            .catch(err => {
                                alert("Error de red al guardar el registro.");
                                btnFinal.disabled = false;
                            });
                    };

                    // Desplegar la ventana flotante
                    document.getElementById('modal-veredicto').classList.remove('oculto');
                }
            });
    }
});