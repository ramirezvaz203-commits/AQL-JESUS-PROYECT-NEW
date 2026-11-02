/**
 * ==============================================================================
 * NIDEC MOTORES REYNOSA - ESTACIÓN DE INSPECCIÓN AQL
 * Lógica Frontend: Candado de Validación, Iframes, Persistencia ante F5 y Dictamen
 * ==============================================================================
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Capturamos los elementos de entrada y botones
    const inputLote = document.getElementById('no_lote');
    const selectUom = document.getElementById('tipo_uom');
    const btnIniciar = document.getElementById('btn-iniciar-verificacion');
    const selectProveedorManual = document.getElementById('select_proveedor_manual');
    const inputProveedorLote = document.getElementById('input_proveedor_lote');
    const sinCaracteristicasEl = document.getElementById('sin_caracteristicas_flag');
    const numParteActivoEl = document.getElementById('num_parte_activo');

    // 2. Capturamos los contenedores y los Iframes
    const listaCaracteristicas = document.getElementById('lista-caracteristicas');
    const contenedorLista = document.getElementById('contenedor-lista');
    const iframeMedicion = document.getElementById('iframe-medicion');
    const iframeVisual = document.getElementById('iframe-visual');

    // 3. Capturamos los contadores de defectos y el ID de la base de datos
    const spanMedibles = document.getElementById('malos-medibles');
    const spanVisuales = document.getElementById('malos-visuales');
    const hiddenIdPrincipal = document.getElementById('id_principal');

    const sinCaracteristicas = (sinCaracteristicasEl && sinCaracteristicasEl.value === 'true') ||
        document.querySelectorAll('.item-caracteristica').length === 0;
    const numParteActivo = numParteActivoEl ? numParteActivoEl.value : '';

    // Alerta nativa de JS si el Número de Parte no tiene características asignadas para evaluar
    if (sinCaracteristicas) {
        setTimeout(function () {
            alert(`⚠️ Atención: El Número de Parte "${numParteActivo}" no tiene características para evaluar asignadas en el catálogo.`);
        }, 120);
    }

    let caractSeleccionada = null;
    let permitirNavegacion = false;

    // --- ALERTA DE SEGURIDAD NATIVA CONTRA RECARGAS ACCIDENTALES (F5) ---
    window.addEventListener('beforeunload', function (e) {
        if (permitirNavegacion) return;

        const evaluadas = document.querySelectorAll('.item-caracteristica.evaluada').length;
        const modalVeredicto = document.getElementById('modal-veredicto');
        const modalVisible = modalVeredicto && !modalVeredicto.classList.contains('oculto');
        const modalSkiplot = document.getElementById('modal-skiplot');
        const modalSkiplotVisible = modalSkiplot && !modalSkiplot.classList.contains('oculto');
        const medibles = parseInt(spanMedibles ? spanMedibles.textContent : '0', 10) || 0;
        const visuales = parseInt(spanVisuales ? spanVisuales.textContent : '0', 10) || 0;

        // Si hay trabajo en curso o dictamen en pantalla, advertir antes de cerrar/recargar
        if (evaluadas > 0 || modalVisible || modalSkiplotVisible || medibles > 0 || visuales > 0) {
            e.preventDefault();
            e.returnValue = '';
            return '';
        }
    });

    // --- PASO 1: EL CANDADO DE SEGURIDAD OPERATIVO ---
    function esProveedorValido() {
        if (!selectProveedorManual) return true;
        return selectProveedorManual.value.trim() !== '';
    }

    function obtenerProveedorActual() {
        if (selectProveedorManual && selectProveedorManual.value.trim() !== '') {
            return selectProveedorManual.value.trim();
        }
        return inputProveedorLote ? inputProveedorLote.value.trim() : '';
    }

    function validarCandado() {
        if (!btnIniciar) return;

        if (sinCaracteristicas) {
            btnIniciar.disabled = true;
            btnIniciar.classList.remove('activo');
            btnIniciar.innerHTML = `<span>🔒</span> Sin características asignadas para evaluar`;
            return;
        }

        const proveedorValido = esProveedorValido();
        const loteValido = inputLote && inputLote.value.trim() !== '';
        const uomValido = selectUom && selectUom.value !== '';
        const caractValida = caractSeleccionada !== null;

        if (proveedorValido && loteValido && uomValido && caractValida) {
            btnIniciar.disabled = false;
            btnIniciar.classList.add('activo');
            btnIniciar.innerHTML = `<span>▶</span> Iniciar Verificación: <strong>${caractSeleccionada.nombre}</strong>`;
        } else {
            btnIniciar.disabled = true;
            btnIniciar.classList.remove('activo');
            let mensajePendiente = "Complete Lote, UOM y seleccione característica";
            if (!proveedorValido) mensajePendiente = "Seleccione el Proveedor asociado al No. de Parte";
            else if (!loteValido) mensajePendiente = "Ingrese el No. de Lote físico";
            else if (!uomValido) mensajePendiente = "Seleccione la Unidad de Medida (UOM)";
            else if (!caractValida) mensajePendiente = "Seleccione una característica de la lista";

            btnIniciar.innerHTML = `<span>🔒</span> ${mensajePendiente}`;
        }
    }

    // Selección obligatoria de Proveedor cuando no fue identificado en el archivo de recepción
    if (selectProveedorManual) {
        selectProveedorManual.addEventListener('change', function () {
            const provElegido = selectProveedorManual.value.trim();
            if (!provElegido) {
                validarCandado();
                return;
            }

            const optSel = selectProveedorManual.options[selectProveedorManual.selectedIndex];
            const aqlMedOpt = optSel ? optSel.getAttribute('data-aql-med') : null;
            const aqlVisOpt = optSel ? optSel.getAttribute('data-aql-vis') : null;
            const mMedOpt = optSel ? optSel.getAttribute('data-muestra-med') : null;
            const mVisOpt = optSel ? optSel.getAttribute('data-muestra-vis') : null;

            // Actualizar visualmente el selector de proveedor de rojo a identificado
            selectProveedorManual.classList.remove('input-proveedor-error', 'select-error-rojo');
            selectProveedorManual.classList.add('select-ok-verde');

            const contenedorCampoProv = document.getElementById('contenedor-campo-proveedor');
            if (contenedorCampoProv) {
                contenedorCampoProv.classList.remove('campo-proveedor-no-identificado');
            }

            const notaProv = document.getElementById('nota-proveedor-error');
            if (notaProv) {
                notaProv.remove();
            }

            // Actualizar chips de AQL y muestras inmediatamente
            const chipAqlMed = document.getElementById('aql-medible-chip-val');
            const chipAqlVis = document.getElementById('aql-visual-chip-val');
            if (chipAqlMed && aqlMedOpt) chipAqlMed.textContent = aqlMedOpt;
            if (chipAqlVis && aqlVisOpt) chipAqlVis.textContent = aqlVisOpt;

            if (mMedOpt !== null) {
                document.querySelectorAll('[id="muestra_medible_val"]').forEach(el => { el.value = mMedOpt; });
            }
            if (mVisOpt !== null) {
                document.querySelectorAll('[id="muestra_visual_val"]').forEach(el => { el.value = mVisOpt; });
            }

            // Actualizar proveedor en modales
            const repProvEl = document.getElementById('rep-proveedor-val');
            if (repProvEl) {
                repProvEl.textContent = provElegido;
                repProvEl.title = provElegido;
            }
            const skProvEl = document.getElementById('skiplot-proveedor-val');
            if (skProvEl) {
                skProvEl.textContent = provElegido;
                skProvEl.title = provElegido;
            }

            validarCandado();

            // Persistir proveedor en backend y recalcular Skip-Lot para ese proveedor
            const urlActProv = document.getElementById('url_actualizar_proveedor') ? document.getElementById('url_actualizar_proveedor').value : '';
            const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';

            if (urlActProv && idPrincipal) {
                const fd = new FormData();
                fd.append('id_principal', idPrincipal);
                fd.append('proveedor', provElegido);

                fetch(urlActProv, {
                    method: 'POST',
                    body: fd,
                    headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
                })
                    .then(res => res.json())
                    .then(data => {
                        if (data.status === 'success') {
                            if (data.aql_medible !== undefined && chipAqlMed) chipAqlMed.textContent = data.aql_medible;
                            if (data.aql_visual !== undefined && chipAqlVis) chipAqlVis.textContent = data.aql_visual;
                            if (data.muestra_medible !== undefined) {
                                document.querySelectorAll('[id="muestra_medible_val"]').forEach(el => { el.value = data.muestra_medible; });
                            }
                            if (data.muestra_visual !== undefined) {
                                document.querySelectorAll('[id="muestra_visual_val"]').forEach(el => { el.value = data.muestra_visual; });
                            }
                            datosSkiplot = data.skiplot || null;

                            const loteVal = inputLote ? inputLote.value.trim() : '';
                            const uomVal = selectUom ? selectUom.value : '';
                            if (loteVal !== '' && uomVal !== '') {
                                verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal);
                            }
                        }
                    })
                    .catch(err => console.warn("Aviso al sincronizar proveedor:", err));
            }
        });
    }

    if (inputLote) {
        inputLote.addEventListener('input', function () {
            const currentId = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            if (currentId) {
                sessionStorage.removeItem('skiplot_descartado_' + currentId);
            }
            salteoDescartadoVoluntario = false;
            validarCandado();
        });
        inputLote.addEventListener('change', function () {
            const loteVal = inputLote.value.trim();
            const uomVal = selectUom ? selectUom.value : '';
            if (loteVal !== '' && uomVal !== '') {
                verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal);
            }
        });
    }
    if (selectUom) {
        selectUom.addEventListener('change', function () {
            validarCandado();
            const loteVal = inputLote ? inputLote.value.trim() : '';
            const uomVal = selectUom.value;
            if (loteVal !== '' && uomVal !== '') {
                verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal);
            }
        });
    }

    // --- BOTÓN DE DIBUJO TÉCNICO (ABRIR PDF DESDE RED UNC) ---
    const btnDibujo = document.getElementById('btn-dibujo');
    if (btnDibujo) {
        btnDibujo.addEventListener('click', function () {
            const urlBuscar = document.getElementById('url_buscar_dibujo') ? document.getElementById('url_buscar_dibujo').value : '';
            const numParte = btnDibujo.dataset.numParte || '';

            if (!urlBuscar || !numParte) {
                alert("No se pudo identificar el número de parte para buscar el plano.");
                return;
            }

            const textoOriginal = btnDibujo.innerHTML;
            btnDibujo.disabled = true;
            btnDibujo.innerHTML = `<span>⏳</span> Buscando plano...`;

            fetch(`${urlBuscar}?num_parte=${encodeURIComponent(numParte)}`)
                .then(response => response.json())
                .then(data => {
                    if (data.status === 'success' && data.url) {
                        window.open(data.url, '_blank');
                    } else {
                        alert(data.message || "No se encontró plano técnico disponible para este número de parte.");
                    }
                })
                .catch(err => {
                    console.error("Error al buscar el dibujo:", err);
                    alert("No fue posible cargar el plano técnico. Intente nuevamente.");
                })
                .finally(() => {
                    btnDibujo.disabled = false;
                    btnDibujo.innerHTML = textoOriginal;
                });
        });
    }

    // --- PASO 2: SELECCIONAR CARACTERÍSTICA DE LA LISTA ---
    if (listaCaracteristicas) {
        listaCaracteristicas.addEventListener('click', function (e) {
            const item = e.target.closest('.item-caracteristica');
            if (item && !item.classList.contains('evaluada')) {
                // Quitar selección a las demás
                document.querySelectorAll('.item-caracteristica').forEach(el => el.classList.remove('seleccionado'));
                item.classList.add('seleccionado');

                // Extraer datos configurados en el dataset HTML
                caractSeleccionada = {
                    id: item.dataset.id,
                    nombre: item.dataset.nombre,
                    min: item.dataset.min,
                    max: item.dataset.max,
                    categoria: item.dataset.categoria,
                    metodo: item.dataset.metodo
                };
                validarCandado();

                // EVALUACIÓN SKIP-LOT:
                // Si el auditor ya definió Lote y UOM, al hacer click en la característica aparece la alerta
                const loteVal = inputLote ? inputLote.value.trim() : '';
                const uomVal = selectUom ? selectUom.value : '';

                if (loteVal !== '' && uomVal !== '') {
                    const esSalteo = verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal);
                    if (esSalteo) {
                        return; // Se detiene y muestra la alerta de Skip-Lot
                    }
                }
            }
        });
    }

    // --- PASO 3: INICIAR VERIFICACIÓN (CARGAR EL IFRAME CORRESPONDIENTE) ---
    if (btnIniciar) {
        btnIniciar.addEventListener('click', function () {
            if (!caractSeleccionada) return;

            const loteVal = inputLote ? inputLote.value.trim() : '';
            const uomVal = selectUom ? selectUom.value : '';

            // Si es Skip-Lot y no se ha descartado voluntariamente, mostrar alerta y detener
            if (loteVal !== '' && uomVal !== '') {
                const esSalteo = verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal);
                if (esSalteo) {
                    return;
                }
            }

            // Ocultamos la lista para desplegar el frame de captura
            if (contenedorLista) contenedorLista.classList.add('oculto');

            const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            const urlBaseMedicion = document.getElementById('url_medicion').value;
            const urlBaseVisual = document.getElementById('url_visual').value;

            // EVALUACIÓN: ¿ES MEDIBLE O VISUAL?
            if (caractSeleccionada.categoria === 'MEDIBLE') {
                const muestra = document.getElementById('muestra_medible_val').value || 1;
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&min=${caractSeleccionada.min}&max=${caractSeleccionada.max}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}`;

                iframeMedicion.src = urlBaseMedicion + params;
                iframeMedicion.classList.remove('oculto');
            } else {
                const muestra = document.getElementById('muestra_visual_val') ? document.getElementById('muestra_visual_val').value : 1;
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}`;

                iframeVisual.src = urlBaseVisual + params;
                iframeVisual.classList.remove('oculto');
            }
        });
    }

    // --- PASO 4: COMUNICACIÓN BIDIRECCIONAL CON LOS IFRAMES ---
    window.actualizarContadores = function (malosMedibles, malosVisuales) {
        if (spanMedibles) {
            spanMedibles.textContent = malosMedibles;
            if (parseInt(malosMedibles, 10) > 0) {
                spanMedibles.style.color = '#dc2626';
            }
        }
        if (spanVisuales) {
            spanVisuales.textContent = malosVisuales;
            if (parseInt(malosVisuales, 10) > 0) {
                spanVisuales.style.color = '#dc2626';
            }
        }
    };

    window.cerrarPanel = function () {
        iframeMedicion.classList.add('oculto');
        iframeVisual.classList.add('oculto');
        iframeMedicion.src = 'about:blank';
        iframeVisual.src = 'about:blank';

        if (contenedorLista) contenedorLista.classList.remove('oculto');

        // Marcar la característica actual como completada
        const itemActivo = document.querySelector('.item-caracteristica.seleccionado');
        if (itemActivo) {
            const idEvaluada = itemActivo.dataset.id;
            itemActivo.classList.remove('seleccionado');
            itemActivo.classList.add('evaluada');
            
            // Añadir marca visual de completado
            const badgeExistente = itemActivo.querySelector('.cat-completada');
            if (!badgeExistente) {
                const badge = document.createElement('span');
                badge.className = 'categoria-badge cat-completada';
                badge.style.backgroundColor = '#dcfce7';
                badge.style.color = '#15803d';
                badge.textContent = '✔ EVALUADA';
                const itemTop = itemActivo.querySelector('.item-top');
                if (itemTop) itemTop.appendChild(badge);
            }

            // Notificar persistencia al servidor para tolerar F5
            registrarCaracteristicaEvaluada(idEvaluada);
        }

        caractSeleccionada = null;
        validarCandado();

        // Escaneo: ¿Se evaluaron todas las características configuradas?
        const totalCaracteristicas = document.querySelectorAll('.item-caracteristica').length;
        const evaluadasTotales = document.querySelectorAll('.item-caracteristica.evaluada').length;

        if (totalCaracteristicas > 0 && totalCaracteristicas === evaluadasTotales) {
            ejecutarCierreInspeccion();
        }
    };

    function registrarCaracteristicaEvaluada(idCaract) {
        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const urlRegistrar = document.getElementById('url_registrar_caracteristica') ? document.getElementById('url_registrar_caracteristica').value : '';
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
        const loteVal = inputLote ? inputLote.value.trim() : '';
        const uomVal = selectUom ? selectUom.value : '';

        if (!urlRegistrar || !idPrincipal) return;

        const fd = new FormData();
        fd.append('id_principal', idPrincipal);
        fd.append('caracteristica_id', idCaract);
        fd.append('lote', loteVal);
        fd.append('uom', uomVal);

        fetch(urlRegistrar, {
            method: 'POST',
            body: fd,
            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
        }).catch(err => console.error("Error registrando avance de característica:", err));
    }

    // --- PASO 5: PRESENTACIÓN DEL MODAL DE DICTAMEN (ACEPTADO O RECHAZADO) ---
    function mostrarModalVeredicto(dictamenData, esRecuperado = false) {
        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const inputLoteVal = (inputLote && inputLote.value.trim()) || dictamenData.lote || 'SIN-LOTE';
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        // 1. Llenar datos de la cabecera del reporte
        const repLoteEl = document.getElementById('rep-lote');
        if (repLoteEl) repLoteEl.textContent = inputLoteVal;

        const repPpmMedEl = document.getElementById('rep-ppm-med');
        if (repPpmMedEl) repPpmMedEl.value = dictamenData.malos_medibles ?? 0;

        const repPpmVisEl = document.getElementById('rep-ppm-vis');
        if (repPpmVisEl) repPpmVisEl.value = dictamenData.malos_visuales ?? 0;

        const repTotEl = document.getElementById('rep-totales');
        if (repTotEl) {
            const tot = (dictamenData.total_defectos !== undefined) 
                ? dictamenData.total_defectos 
                : ((dictamenData.malos_medibles || 0) + (dictamenData.malos_visuales || 0));
            repTotEl.value = tot;
        }

        // 1.1 Obtener muestras AQL y conteos de defectos para métricas PPM
        const inputMuestraMed = document.getElementById('muestra_medible_val');
        const inputMuestraVis = document.getElementById('muestra_visual_val');

        const muestraMedible = parseInt(dictamenData.muestra_medible || (inputMuestraMed ? inputMuestraMed.value : 0), 10) || 0;
        const muestraVisual = parseInt(dictamenData.muestra_visual || (inputMuestraVis ? inputMuestraVis.value : 0), 10) || 0;

        const defMed = Number(dictamenData.malos_medibles ?? 0);
        const defVis = Number(dictamenData.malos_visuales ?? 0);

        // 1.2 Calcular Partes Por Millón (PPM) y Porcentajes de Rechazo acotados al 100% de la muestra
        const defMedAcotado = muestraMedible > 0 ? Math.min(defMed, muestraMedible) : 0;
        const defVisAcotado = muestraVisual > 0 ? Math.min(defVis, muestraVisual) : 0;
        const muestraCombinada = muestraMedible + muestraVisual;

        const ppmMed = (defMedAcotado > 0 && muestraMedible > 0)
            ? Math.min(1000000, (defMedAcotado / muestraMedible) * 1000000)
            : Math.min(1000000, Number(dictamenData.ppm_medible || 0));

        const pctMed = (defMedAcotado > 0 && muestraMedible > 0)
            ? Math.min(100, (defMedAcotado / muestraMedible) * 100)
            : Math.min(100, Number(dictamenData.pct_medible || dictamenData.porcentaje_medible || 0));

        const ppmVis = (defVisAcotado > 0 && muestraVisual > 0)
            ? Math.min(1000000, (defVisAcotado / muestraVisual) * 1000000)
            : Math.min(1000000, Number(dictamenData.ppm_visual || 0));

        const pctVis = (defVisAcotado > 0 && muestraVisual > 0)
            ? Math.min(100, (defVisAcotado / muestraVisual) * 100)
            : Math.min(100, Number(dictamenData.pct_visual || dictamenData.porcentaje_visual || 0));

        const ppmTot = ((defMedAcotado + defVisAcotado) > 0 && muestraCombinada > 0)
            ? Math.min(1000000, ((defMedAcotado + defVisAcotado) / muestraCombinada) * 1000000)
            : Math.min(1000000, Number(dictamenData.ppm_total || 0));

        const pctTot = ((defMedAcotado + defVisAcotado) > 0 && muestraCombinada > 0)
            ? Math.min(100, ((defMedAcotado + defVisAcotado) / muestraCombinada) * 100)
            : Math.min(100, Number(dictamenData.pct_total || 0));

        // Formateador con redondeo a 2 decimales para recuadros simétricos
        const formatearPpm = (val) => Number(val || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        const formatearPct = (val) => Number(val || 0).toFixed(2) + '%';

        // Llenar campos de PPMs
        const repPpmMedValEl = document.getElementById('rep-ppm-med-val');
        if (repPpmMedValEl) repPpmMedValEl.value = `${formatearPpm(ppmMed)} PPM`;

        const repPctMedEl = document.getElementById('rep-pct-med');
        if (repPctMedEl) repPctMedEl.textContent = formatearPct(pctMed);

        const repPpmVisValEl = document.getElementById('rep-ppm-vis-val');
        if (repPpmVisValEl) repPpmVisValEl.value = `${formatearPpm(ppmVis)} PPM`;

        const repPctVisEl = document.getElementById('rep-pct-vis');
        if (repPctVisEl) repPctVisEl.textContent = formatearPct(pctVis);

        const repPpmTotValEl = document.getElementById('rep-ppm-tot-val');
        if (repPpmTotValEl) repPpmTotValEl.value = `${formatearPpm(ppmTot)} PPM`;

        const repPctTotEl = document.getElementById('rep-pct-tot');
        if (repPctTotEl) repPctTotEl.textContent = formatearPct(pctTot);

        // Subtítulos informativos con tamaños de muestra AQL
        const repSubMedEl = document.getElementById('rep-sub-med');
        if (repSubMedEl && muestraMedible > 0) {
            repSubMedEl.textContent = `Muestra: ${muestraMedible}`;
        }

        const repSubVisEl = document.getElementById('rep-sub-vis');
        if (repSubVisEl && muestraVisual > 0) {
            repSubVisEl.textContent = `Muestra: ${muestraVisual}`;
        }

        const cartel = document.getElementById('cartel-veredicto');
        const texto = document.getElementById('texto-veredicto');
        const textoSub = document.getElementById('texto-veredicto-sub');
        const icono = document.getElementById('cartel-icono');
        const camposRechazo = document.getElementById('campos-rechazo');
        const seccionEtiquetas = document.getElementById('seccion-etiquetas');
        const btnFinal = document.getElementById('btn-accion-final');
        const alertaImpresion = document.getElementById('alerta-impresion');
        const avisoRecuperacion = document.getElementById('aviso-recuperacion');

        if (avisoRecuperacion) {
            if (esRecuperado) {
                avisoRecuperacion.classList.remove('oculto');
            } else {
                avisoRecuperacion.classList.add('oculto');
            }
        }

        btnFinal.disabled = false;
        btnFinal.classList.add('activo');

        if (alertaImpresion) {
            alertaImpresion.className = 'alerta-impresion oculto';
            alertaImpresion.textContent = '';
        }

        // 2. Personalización según veredicto (Aceptado o Rechazado)
        const cardPpmMed = document.getElementById('card-ppm-med');
        const cardPpmVis = document.getElementById('card-ppm-vis');
        const cardPpmTot = document.getElementById('card-ppm-tot');

        if (dictamenData.veredicto === 'RECHAZADO') {
            cartel.className = 'cartel-estado cartel-rechazado';
            texto.textContent = 'LOTE RECHAZADO';
            if (textoSub) {
                textoSub.textContent = 'Se detectaron defectos críticos que superan el umbral militar C=0.';
            }
            if (icono) icono.textContent = '✖';
            
            camposRechazo.classList.remove('oculto');
            if (seccionEtiquetas) seccionEtiquetas.classList.add('oculto');

            // Mostrar tarjetas de PPM únicamente en lotes RECHAZADOS
            [cardPpmMed, cardPpmVis, cardPpmTot].forEach(card => {
                if (card) {
                    card.classList.remove('oculto');
                    card.style.display = '';
                }
            });

            btnFinal.style.background = 'linear-gradient(135deg, #b91c1c 0%, #dc2626 100%)';
            btnFinal.innerHTML = `
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="12" cy="12" r="10"></circle>
                    <line x1="15" y1="9" x2="9" y2="15"></line>
                    <line x1="9" y1="9" x2="15" y2="15"></line>
                </svg>
                Registrar Rechazo y Concluir
            `;
        } else {
            cartel.className = 'cartel-estado cartel-aceptado';
            texto.textContent = 'LOTE ACEPTADO';
            if (textoSub) {
                textoSub.textContent = 'El lote cumple al 100% con los criterios de calidad y muestreo militar C=0.';
            }
            if (icono) icono.textContent = '✔';

            camposRechazo.classList.add('oculto');
            if (seccionEtiquetas) seccionEtiquetas.classList.remove('oculto');

            // Ocultar tarjetas de PPM en lotes ACEPTADOS (exclusivas para lotes rechazados)
            [cardPpmMed, cardPpmVis, cardPpmTot].forEach(card => {
                if (card) {
                    card.classList.add('oculto');
                    card.style.display = 'none';
                }
            });

            btnFinal.style.background = 'linear-gradient(135deg, #15803d 0%, #16a34a 100%)';
            btnFinal.innerHTML = `
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
                    <polyline points="17 21 17 13 7 13 7 21"></polyline>
                    <polyline points="7 3 7 8 15 8"></polyline>
                </svg>
                Guardar Dictamen y Concluir Lote
            `;
        }

        // 3. Configuración del Stepper de Cantidad de Etiquetas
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

        // 4. Impresión de Etiquetas Físicas Zebra
        const btnImprimir = document.getElementById('btn-imprimir-etiqueta');
        const urlImprimirEl = document.getElementById('url_imprimir_etiqueta');

        if (btnImprimir && urlImprimirEl) {
            btnImprimir.onclick = function () {
                const cantidad = cantInput ? parseInt(cantInput.value, 10) || 1 : 1;
                const urlImprimir = urlImprimirEl.value;

                btnImprimir.disabled = true;
                const textoOriginal = btnImprimir.innerHTML;
                btnImprimir.innerHTML = `<span>⏳</span> Enviando a Zebra...`;

                if (alertaImpresion) {
                    alertaImpresion.className = 'alerta-impresion oculto';
                    alertaImpresion.textContent = '';
                }

                const formDataPrint = new FormData();
                formDataPrint.append('lote', inputLoteVal);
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
                            alertaImpresion.textContent = '✖ Error de comunicación con la impresora de etiquetas.';
                        }
                    });
            };
        }

        // 5. Botón de Guardado Definitivo
        btnFinal.onclick = function () {
            btnFinal.disabled = true;
            btnFinal.innerHTML = `<span>⏳</span> Guardando resultado de inspección...`;

            const formDataCierre = new FormData();
            formDataCierre.append('id_principal', idPrincipal);
            formDataCierre.append('lote', inputLoteVal);
            formDataCierre.append('estado', dictamenData.veredicto);
            formDataCierre.append('proveedor', obtenerProveedorActual());

            const mMedEl = document.getElementById('muestra_medible_val');
            const mVisEl = document.getElementById('muestra_visual_val');
            formDataCierre.append('muestra_medible', mMedEl ? mMedEl.value : '0');
            formDataCierre.append('muestra_visual', mVisEl ? mVisEl.value : '0');

            if (dictamenData.veredicto === 'RECHAZADO') {
                formDataCierre.append('num_or', document.getElementById('input-or') ? document.getElementById('input-or').value.trim() : '');
                formDataCierre.append('num_scar', document.getElementById('input-scar') ? document.getElementById('input-scar').value.trim() : '');
                formDataCierre.append('num_desviacion', document.getElementById('input-desviacion') ? document.getElementById('input-desviacion').value.trim() : '');
                formDataCierre.append('comentarios', document.getElementById('input-comentarios-rechazo') ? document.getElementById('input-comentarios-rechazo').value.trim() : '');
            }

            const urlGuardar = document.getElementById('url_guardar_cierre').value;

            fetch(urlGuardar, {
                method: 'POST',
                body: formDataCierre,
                headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
            })
                .then(res => res.json())
                .then(resData => {
                    if (resData.status === 'success') {
                        permitirNavegacion = true; // Desactiva alerta beforeunload
                        mostrarModalPostInspeccion(resData, dictamenData.veredicto, inputLoteVal);
                    } else {
                        alert("Error al guardar el cierre del lote: " + (resData.message || 'Error desconocido'));
                        btnFinal.disabled = false;
                    }
                })
                .catch(err => {
                    alert("No se pudo guardar el registro. Intente nuevamente.");
                    btnFinal.disabled = false;
                });
        };

        // Candado en la pantalla de fondo: bloquear cambios si el dictamen ya está listo
        if (inputLote) inputLote.readOnly = true;
        if (selectUom) selectUom.disabled = true;
        if (selectProveedorManual) selectProveedorManual.disabled = true;
        if (btnIniciar) {
            btnIniciar.disabled = true;
            btnIniciar.classList.remove('activo');
            btnIniciar.innerHTML = `<span>🔒</span> Inspección Concluida (${dictamenData.veredicto})`;
        }

        // Mostrar ventana modal
        const modalVeredicto = document.getElementById('modal-veredicto');
        if (modalVeredicto) modalVeredicto.classList.remove('oculto');
    }

    // --- PASO 6: CIERRE DEFINITIVO Y CONSULTA DE DICTAMEN AJAX ---
    function ejecutarCierreInspeccion() {
        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const urlDictamen = document.getElementById('url_dictamen').value;
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
        const inputLoteVal = inputLote ? inputLote.value.trim() : '';
        const selectUomVal = selectUom ? selectUom.value : '';

        const formData = new FormData();
        formData.append('id_principal', idPrincipal);
        formData.append('lote', inputLoteVal);
        formData.append('uom', selectUomVal);

        const mMedEl = document.getElementById('muestra_medible_val');
        const mVisEl = document.getElementById('muestra_visual_val');
        formData.append('muestra_medible', mMedEl ? mMedEl.value : '0');
        formData.append('muestra_visual', mVisEl ? mVisEl.value : '0');

        fetch(urlDictamen, {
            method: 'POST',
            body: formData,
            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
        })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    mostrarModalVeredicto(data, false);
                } else {
                    alert("Error al calcular dictamen: " + (data.message || 'Error'));
                }
            })
            .catch(err => {
                console.error("Error al obtener dictamen:", err);
                alert("Error de comunicación al calcular el dictamen final.");
            });
    }

    // --- PASO 7: REINICIAR / DESCARTAR INSPECCIÓN LIMPIAMENTE A 0 DEFECTOS ---
    function solicitarReinicioInspeccion() {
        const confirmacion = confirm(
            "⚠️ ATENCIÓN: ¿Deseas descartar los datos de esta inspección y reiniciar desde cero?\n\n" +
            "• Se pondrán los contadores de defectos en 0.\n" +
            "• Se desbloquearán las características para que puedas medirlas de nuevo.\n" +
            "• Se evitarán conteos dobles de defectos.\n\n" +
            "Presiona 'Aceptar' para reiniciar o 'Cancelar' para continuar."
        );
        if (!confirmacion) return;

        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const urlReiniciar = document.getElementById('url_reiniciar_inspeccion') ? document.getElementById('url_reiniciar_inspeccion').value : '';
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        if (!urlReiniciar || !idPrincipal) return;

        const fd = new FormData();
        fd.append('id_principal', idPrincipal);

        fetch(urlReiniciar, {
            method: 'POST',
            body: fd,
            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
        })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'success') {
                    if (idPrincipal) {
                        sessionStorage.removeItem('skiplot_descartado_' + idPrincipal);
                    }
                    permitirNavegacion = true; // Desactiva alerta beforeunload
                    window.location.reload();
                } else {
                    alert("Error al reiniciar inspección: " + (data.message || 'Error desconocido'));
                }
            })
            .catch(err => {
                console.error("Error:", err);
                alert("Error de conexión al solicitar el reinicio de la inspección.");
            });
    }

    // Conectar botones de Descartar / Reiniciar
    const btnDescartarModal = document.getElementById('btn-descartar-dictamen');
    if (btnDescartarModal) {
        btnDescartarModal.addEventListener('click', solicitarReinicioInspeccion);
    }

    const btnReiniciarTopbar = document.getElementById('btn-reiniciar-topbar');
    if (btnReiniciarTopbar) {
        btnReiniciarTopbar.addEventListener('click', solicitarReinicioInspeccion);
    }

    // --- PASO 8: DETECCIÓN DE ESTADO PREVIO TRAS RECARGA (F5) ---
    const elDictamenPrevio = document.getElementById('datos-dictamen-previo');
    let dictamenPrevio = null;
    if (elDictamenPrevio && elDictamenPrevio.textContent.trim()) {
        try {
            dictamenPrevio = JSON.parse(elDictamenPrevio.textContent);
        } catch (e) {
            dictamenPrevio = null;
        }
    }

    if (dictamenPrevio && dictamenPrevio.concluido) {
        // Restaurar de inmediato el modal de dictamen final
        mostrarModalVeredicto(dictamenPrevio, true);
    } else {
        // Validar candado inicial (por si Lote y UOM ya estaban precargados en la sesión)
        validarCandado();
    }

    // =========================================================================
    // INTEGRACIÓN SKIP-LOT (ISO 2859-3): EVALUACIÓN, MODAL SIMÉTRICO Y PERSISTENCIA
    // =========================================================================
    const elDatosSkiplot = document.getElementById('datos-skiplot');
    let datosSkiplot = null;
    if (elDatosSkiplot && elDatosSkiplot.textContent.trim()) {
        try {
            datosSkiplot = JSON.parse(elDatosSkiplot.textContent);
        } catch (e) {
            datosSkiplot = null;
        }
    }

    const currentIdPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
    const fueDescartadoEnSesion = sessionStorage.getItem('skiplot_descartado_' + currentIdPrincipal) === '1';
    let salteoDescartadoVoluntario = fueDescartadoEnSesion;

    // Si el lote llegó en Auditoría Sorpresa, mostrar banner informativo de inmediato
    if (datosSkiplot && datosSkiplot.auditoria_sorpresa) {
        const bannerSorpresa = document.getElementById('banner-auditoria-sorpresa');
        if (bannerSorpresa) {
            bannerSorpresa.classList.remove('oculto');
        }
    }

    function mostrarModalSkipLot(data, loteVal, uomVal, esRecuperado = false) {
        const modalSkiplot = document.getElementById('modal-skiplot');
        if (!modalSkiplot) return;

        // Aviso si el dictamen de Skip-Lot fue recuperado tras recargar la página (F5)
        const avisoRecuperacion = document.getElementById('aviso-recuperacion-skiplot');
        if (avisoRecuperacion) {
            if (esRecuperado) {
                avisoRecuperacion.classList.remove('oculto');
            } else {
                avisoRecuperacion.classList.add('oculto');
            }
        }

        const loteFinal = loteVal || (inputLote ? inputLote.value.trim() : '');
        const uomFinal = uomVal || (selectUom ? selectUom.value : '');

        const loteValEl = document.getElementById('skiplot-lote-val');
        if (loteValEl) loteValEl.textContent = loteFinal || '---';

        const uomValEl = document.getElementById('skiplot-uom-val');
        if (uomValEl) uomValEl.textContent = uomFinal;

        const motivoEl = document.getElementById('skiplot-motivo-sub');
        if (motivoEl && data && data.motivo) {
            motivoEl.textContent = data.motivo;
        }

        const cantInput = document.getElementById('cant-skiplot-etiquetas');
        if (cantInput) cantInput.value = '1';

        const alertaImpresionSkiplot = document.getElementById('alerta-impresion-skiplot');
        if (alertaImpresionSkiplot) {
            alertaImpresionSkiplot.className = 'alerta-impresion oculto';
            alertaImpresionSkiplot.textContent = '';
        }

        const btnAprobar = document.getElementById('btn-aprobar-skiplot');
        if (btnAprobar) {
            btnAprobar.disabled = false;
            btnAprobar.innerHTML = `
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="20 6 9 17 4 12"></polyline>
                </svg>
                Aprobar y Liberar a Inventario
            `;
        }

        modalSkiplot.classList.remove('oculto');
    }

    // --- RESTAURACIÓN AUTOMÁTICA DEL MODAL SKIP-LOT TRAS RECARGA (F5) ---
    // Solo se restaura si el auditor YA había capturado manualmente el No. de Lote y el Tipo de UOM
    if (datosSkiplot && (datosSkiplot.decision === 'SALTAR' || datosSkiplot.es_skiplot) && !salteoDescartadoVoluntario && (!dictamenPrevio || !dictamenPrevio.concluido)) {
        const lotePreCargado = (inputLote && inputLote.value.trim()) || datosSkiplot.lote || '';
        const uomPreCargado = (selectUom && selectUom.value) || datosSkiplot.uom || '';

        if (datosSkiplot.recuperado && lotePreCargado !== '' && uomPreCargado !== '') {
            if (inputLote && !inputLote.value) {
                inputLote.value = lotePreCargado;
            }
            if (selectUom && !selectUom.value) {
                selectUom.value = uomPreCargado;
            }
            validarCandado();
            mostrarModalSkipLot(datosSkiplot, lotePreCargado, uomPreCargado, true);
        }
    }

    function verificarSkipLotAlSeleccionarCaracteristica(loteVal, uomVal) {
        if (salteoDescartadoVoluntario) return false;
        if (sinCaracteristicas || !esProveedorValido()) return false;
        if (!loteVal || !uomVal) return false;

        // 1. Evaluación instantánea con los datos pre-calculados del servidor
        if (datosSkiplot) {
            if (datosSkiplot.decision === 'SALTAR' || datosSkiplot.es_skiplot) {
                mostrarModalSkipLot(datosSkiplot, loteVal, uomVal, false);
                // Persistir en segundo plano el Lote y UOM capturados por el auditor para soporte F5
                const urlEvaluar = document.getElementById('url_evaluar_skiplot') ? document.getElementById('url_evaluar_skiplot').value : '';
                const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
                const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';
                if (urlEvaluar && idPrincipal) {
                    const fd = new FormData();
                    fd.append('id_principal', idPrincipal);
                    fd.append('lote', loteVal);
                    fd.append('uom', uomVal);
                    fetch(urlEvaluar, {
                        method: 'POST',
                        body: fd,
                        headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
                    }).catch(() => {});
                }
                return true;
            }
            return false;
        }

        // 2. Respaldo vía AJAX si no vinieron en la plantilla inicial
        const urlEvaluar = document.getElementById('url_evaluar_skiplot') ? document.getElementById('url_evaluar_skiplot').value : '';
        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';

        if (!urlEvaluar || !idPrincipal) return false;

        const fd = new FormData();
        fd.append('id_principal', idPrincipal);
        fd.append('lote', loteVal);
        fd.append('uom', uomVal);

        fetch(urlEvaluar, {
            method: 'POST',
            body: fd,
            headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
        })
            .then(res => res.json())
            .then(data => {
                datosSkiplot = data;
                if ((data.es_skiplot || data.decision === 'SALTAR') && !salteoDescartadoVoluntario) {
                    mostrarModalSkipLot(data, loteVal, uomVal, false);
                } else if (data.auditoria_sorpresa) {
                    const bannerSorpresa = document.getElementById('banner-auditoria-sorpresa');
                    if (bannerSorpresa) bannerSorpresa.classList.remove('oculto');
                }
            })
            .catch(err => {
                console.warn("Aviso: No se pudo consultar estado de Skip-Lot:", err);
            });

        return false;
    }

    // Configuración del Stepper y Botón de Impresión de Etiquetas en el Modal Skip-Lot
    const cantSkiplotInput = document.getElementById('cant-skiplot-etiquetas');
    const btnRestarSkiplot = document.getElementById('btn-restar-skiplot-etiqueta');
    const btnSumarSkiplot = document.getElementById('btn-sumar-skiplot-etiqueta');
    const btnImprimirSkiplot = document.getElementById('btn-imprimir-skiplot-etiqueta');
    const alertaImpresionSkiplot = document.getElementById('alerta-impresion-skiplot');

    if (btnRestarSkiplot && cantSkiplotInput) {
        btnRestarSkiplot.onclick = function () {
            let val = parseInt(cantSkiplotInput.value, 10) || 1;
            if (val > 1) cantSkiplotInput.value = val - 1;
        };
    }
    if (btnSumarSkiplot && cantSkiplotInput) {
        btnSumarSkiplot.onclick = function () {
            let val = parseInt(cantSkiplotInput.value, 10) || 1;
            if (val < 99) cantSkiplotInput.value = val + 1;
        };
    }

    if (btnImprimirSkiplot) {
        btnImprimirSkiplot.onclick = function () {
            const cantidad = cantSkiplotInput ? parseInt(cantSkiplotInput.value, 10) || 1 : 1;
            const urlImprimir = document.getElementById('url_imprimir_etiqueta') ? document.getElementById('url_imprimir_etiqueta').value : '';
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';
            const inputLoteVal = (inputLote && inputLote.value.trim()) || '0';

            btnImprimirSkiplot.disabled = true;
            const textoOriginal = btnImprimirSkiplot.innerHTML;
            btnImprimirSkiplot.innerHTML = `<span>⏳</span> Enviando a Zebra...`;

            if (alertaImpresionSkiplot) {
                alertaImpresionSkiplot.className = 'alerta-impresion oculto';
                alertaImpresionSkiplot.textContent = '';
            }

            const formDataPrint = new FormData();
            formDataPrint.append('lote', inputLoteVal);
            formDataPrint.append('cantidad', cantidad);

            fetch(urlImprimir, {
                method: 'POST',
                body: formDataPrint,
                headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
            })
                .then(res => res.json())
                .then(printData => {
                    btnImprimirSkiplot.disabled = false;
                    btnImprimirSkiplot.innerHTML = textoOriginal;

                    if (alertaImpresionSkiplot) {
                        alertaImpresionSkiplot.classList.remove('oculto');
                        if (printData.status === 'success') {
                            alertaImpresionSkiplot.className = 'alerta-impresion exito';
                            alertaImpresionSkiplot.textContent = `✔ ${printData.message}`;
                        } else {
                            alertaImpresionSkiplot.className = 'alerta-impresion error';
                            alertaImpresionSkiplot.textContent = `✖ ${printData.message}`;
                        }
                    }
                })
                .catch(err => {
                    btnImprimirSkiplot.disabled = false;
                    btnImprimirSkiplot.innerHTML = textoOriginal;
                    if (alertaImpresionSkiplot) {
                        alertaImpresionSkiplot.classList.remove('oculto');
                        alertaImpresionSkiplot.className = 'alerta-impresion error';
                        alertaImpresionSkiplot.textContent = '✖ Error de comunicación con la impresora de etiquetas.';
                    }
                });
        };
    }

    // Configuración del botón de Aprobación Definitiva en Modal Skip-Lot
    const btnAprobarSkiplot = document.getElementById('btn-aprobar-skiplot');
    if (btnAprobarSkiplot) {
        btnAprobarSkiplot.addEventListener('click', function () {
            const urlAprobar = document.getElementById('url_aprobar_skiplot') ? document.getElementById('url_aprobar_skiplot').value : '';
            const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';
            const loteVal = inputLote ? inputLote.value.trim() : '';
            const uomVal = selectUom ? selectUom.value : '';

            btnAprobarSkiplot.disabled = true;
            btnAprobarSkiplot.innerHTML = `<span>⏳</span> Liberando lote a inventario...`;

            const fd = new FormData();
            fd.append('id_principal', idPrincipal);
            fd.append('lote', loteVal);
            fd.append('uom', uomVal);

            fetch(urlAprobar, {
                method: 'POST',
                body: fd,
                headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
            })
                .then(async res => {
                    let resData;
                    try {
                        resData = await res.json();
                    } catch (e) {
                        resData = { status: 'error', message: `Respuesta no válida del servidor (código ${res.status})` };
                    }

                    if (!res.ok || resData.status !== 'success') {
                        throw new Error(resData.message || `Error del servidor (${res.status})`);
                    }
                    return resData;
                })
                .then(resData => {
                    const currentId = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
                    if (currentId) {
                        sessionStorage.removeItem('skiplot_descartado_' + currentId);
                    }
                    permitirNavegacion = true;
                    mostrarModalPostInspeccion(resData, 'SKIPLOT', loteVal);
                })
                .catch(err => {
                    console.error("Error en aprobación Skip-Lot:", err);
                    alert("Error al procesar aprobación Skip-Lot: " + err.message);
                    btnAprobarSkiplot.disabled = false;
                    btnAprobarSkiplot.innerHTML = `
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <polyline points="20 6 9 17 4 12"></polyline>
                        </svg>
                        Aprobar y Liberar a Inventario
                    `;
                });
        });
    }

    // Botón para descartar el salteo y realizar auditoría física manual
    const btnCancelarSkiplot = document.getElementById('btn-cancelar-skiplot');
    if (btnCancelarSkiplot) {
        btnCancelarSkiplot.addEventListener('click', function () {
            salteoDescartadoVoluntario = true;
            const currentId = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            if (currentId) {
                sessionStorage.setItem('skiplot_descartado_' + currentId, '1');
            }

            const modalSkiplot = document.getElementById('modal-skiplot');
            if (modalSkiplot) {
                modalSkiplot.classList.add('oculto');
            }

            // Notificar al servidor para evitar reaparición ante F5
            const urlDescartar = document.getElementById('url_descartar_skiplot') ? document.getElementById('url_descartar_skiplot').value : '';
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '';
            if (urlDescartar && currentId) {
                const fd = new FormData();
                fd.append('id_principal', currentId);
                fetch(urlDescartar, {
                    method: 'POST',
                    body: fd,
                    headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken }
                }).catch(e => console.warn("Aviso: No se pudo registrar descarte en backend:", e));
            }
        });
    }

    // =========================================================================
    // MODAL DE NAVEGACIÓN POST-INSPECCIÓN (SIGUIENTE LOTE / PRIORIDADES / REPORTES)
    // =========================================================================
    function mostrarModalPostInspeccion(resData, veredictoModo, loteTexto) {
        const modalVeredicto = document.getElementById('modal-veredicto');
        const modalSkiplot = document.getElementById('modal-skiplot');
        const modalPost = document.getElementById('modal-post-inspeccion');

        if (modalVeredicto) modalVeredicto.classList.add('oculto');
        if (modalSkiplot) modalSkiplot.classList.add('oculto');

        if (!modalPost) {
            window.location.href = resData.url_prioridades || resData.url_redireccion;
            return;
        }

        const bannerEl = document.getElementById('post-inspeccion-banner');
        const bannerIcono = document.getElementById('post-banner-icono');
        const bannerTitulo = document.getElementById('post-banner-titulo');
        const bannerSub = document.getElementById('post-banner-sub');

        if (veredictoModo === 'RECHAZADO') {
            if (bannerEl) bannerEl.className = 'post-inspeccion-banner post-banner-rechazado';
            if (bannerIcono) bannerIcono.textContent = '✖';
            if (bannerTitulo) bannerTitulo.textContent = `Lote ${loteTexto || ''} registrado como RECHAZADO`;
            if (bannerSub) bannerSub.textContent = 'El dictamen de rechazo y métricas PPM han sido guardados en el historial.';
        } else if (veredictoModo === 'SKIPLOT') {
            if (bannerEl) bannerEl.className = 'post-inspeccion-banner post-banner-skiplot';
            if (bannerIcono) bannerIcono.textContent = '⚡';
            if (bannerTitulo) bannerTitulo.textContent = `Lote ${loteTexto || ''} liberado por Skip-Lot (ISO 2859-3)`;
            if (bannerSub) bannerSub.textContent = 'El lote fue aprobado automáticamente a inventario disponible.';
        } else {
            if (bannerEl) bannerEl.className = 'post-inspeccion-banner post-banner-aceptado';
            if (bannerIcono) bannerIcono.textContent = '✔';
            if (bannerTitulo) bannerTitulo.textContent = `Lote ${loteTexto || ''} registrado como ACEPTADO`;
            if (bannerSub) bannerSub.textContent = 'El dictamen de aprobación ha sido guardado exitosamente en el historial.';
        }

        const sigInfo = resData.siguiente_lote || {};
        const haySiguiente = Boolean(resData.hay_siguiente_lote && sigInfo.hay_siguiente);

        const badgeCola = document.getElementById('post-cola-badge');
        const restantesEl = document.getElementById('post-cola-restantes');
        const detalleColaEl = document.getElementById('post-cola-detalle');
        const lblSigTitulo = document.getElementById('lbl-post-siguiente-titulo');
        const lblSigSub = document.getElementById('lbl-post-siguiente-sub');

        if (haySiguiente) {
            if (badgeCola) {
                badgeCola.textContent = sigInfo.es_urgente ? '🔥 SIGUIENTE EN COLA (URGENTE)' : '📦 SIGUIENTE EN COLA';
                badgeCola.className = sigInfo.es_urgente ? 'post-cola-badge badge-urgente' : 'post-cola-badge';
            }
            if (restantesEl) {
                restantesEl.textContent = `${sigInfo.total_restantes} lote(s) pendiente(s)`;
            }
            if (detalleColaEl) {
                detalleColaEl.innerHTML = `
                    Próximo lote listo: <strong>#${sigInfo.id_siguiente} &bull; Parte ${sigInfo.num_parte_siguiente}</strong>
                    (Proveedor: <strong>${sigInfo.proveedor_siguiente}</strong> &bull; Cantidad: <strong>${sigInfo.cantidad_siguiente}</strong>)
                `;
            }
            if (lblSigTitulo) lblSigTitulo.textContent = `Ir al Siguiente Lote a Evaluar (${sigInfo.num_parte_siguiente})`;
            if (lblSigSub) lblSigSub.textContent = `Continuar inmediatamente con el Lote #${sigInfo.id_siguiente} en la estación de inspección`;
        } else {
            if (badgeCola) {
                badgeCola.textContent = '✔ COLA COMPLETADA';
                badgeCola.className = 'post-cola-badge badge-completada';
            }
            if (restantesEl) {
                restantesEl.textContent = '0 lotes pendientes';
            }
            if (detalleColaEl) {
                detalleColaEl.innerHTML = `No hay más lotes en espera de inspección en este momento. Al elegir siguiente lote se recargará <strong>Prioridades Asignadas</strong>.`;
            }
            if (lblSigTitulo) lblSigTitulo.textContent = 'Siguiente Lote (Cola vacía — Ir a Prioridades Asignadas)';
            if (lblSigSub) lblSigSub.textContent = 'Ya no hay más lotes por inspeccionar; se recargará la página de Prioridades Asignadas';
        }

        const btnPostSiguiente = document.getElementById('btn-post-siguiente-lote');
        const btnPostPrioridades = document.getElementById('btn-post-prioridades');
        const btnPostReportes = document.getElementById('btn-post-reportes');

        const urlSiguiente = resData.url_siguiente_lote || resData.url_prioridades;
        const urlPrioridades = resData.url_prioridades || '/prioridades/';
        const urlReportes = resData.url_reportes || resData.url_redireccion;

        if (btnPostSiguiente) {
            btnPostSiguiente.onclick = function () {
                permitirNavegacion = true;
                window.location.href = urlSiguiente;
            };
        }
        if (btnPostPrioridades) {
            btnPostPrioridades.onclick = function () {
                permitirNavegacion = true;
                window.location.href = urlPrioridades;
            };
        }
        if (btnPostReportes) {
            btnPostReportes.onclick = function () {
                permitirNavegacion = true;
                window.location.href = urlReportes;
            };
        }

        modalPost.classList.remove('oculto');
    }
});
;
