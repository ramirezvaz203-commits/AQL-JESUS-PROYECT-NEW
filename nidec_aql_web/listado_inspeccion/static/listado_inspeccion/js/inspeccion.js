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

    // 2.1 Capturamos los elementos de la tabla individual de piezas y modal de corrección
    const cuerpoInspeccion = document.querySelector('.cuerpo-inspeccion');
    const contenedorTablaPiezas = document.getElementById('contenedor-tabla-piezas');
    const tbodyPiezasDetalle = document.getElementById('tbody-piezas-detalle');
    const tablaPiezasTitulo = document.getElementById('tabla-piezas-titulo');
    const tablaPiezasEsp = document.getElementById('tabla-piezas-especificacion');
    const tablaPiezasMet = document.getElementById('tabla-piezas-metodo');
    const tablaPiezasContador = document.getElementById('tabla-piezas-contador');
    const btnCerrarTablaPiezas = document.getElementById('btn-cerrar-tabla-piezas');
    const btnTogglePanelTabla = document.getElementById('btn-toggle-panel-tabla');
    let usuarioCerroPanelManualmente = false;

    const modalCorregir = document.getElementById('modal-corregir-lectura');
    const corregirPiezaNum = document.getElementById('corregir-pieza-num');
    const corregirPiezaEsp = document.getElementById('corregir-pieza-esp');
    const corregirPiezaPrevia = document.getElementById('corregir-pieza-previa');
    const inputNuevoValorCorregir = document.getElementById('input-nuevo-valor-corregir');
    const wrapOpcionesVisual = document.getElementById('wrap-opciones-visual');
    const alertaErrorCorregir = document.getElementById('alerta-error-corregir');
    const btnCancelarCorregir = document.getElementById('btn-cancelar-corregir');
    const btnConfirmarCorregir = document.getElementById('btn-confirmar-corregir');
    const btnVisBueno = document.getElementById('btn-vis-bueno');
    const btnVisMalo = document.getElementById('btn-vis-malo');
    const urlCorregir = document.getElementById('url_corregir_lectura') ? document.getElementById('url_corregir_lectura').value : '';

    // Memoria local de lecturas de piezas persistida desde BD/sesión
    let lecturasMemoria = [];
    const scriptLecturas = document.getElementById('datos-lecturas-previas');
    if (scriptLecturas) {
        try {
            lecturasMemoria = JSON.parse(scriptLecturas.textContent) || [];
        } catch (err) {
            console.warn("No se pudieron cargar lecturas previas:", err);
            lecturasMemoria = [];
        }
    }

    /**
     * Sincroniza la apariencia visual de una característica evaluada:
     * Si tuvo piezas rechazadas, marca la línea lateral en ROJO y actualiza el badge.
     * Si no tiene defectos (o fueron corregidos), marca la línea lateral en VERDE.
     */
    function actualizarEstadoRechazoCaracteristica(caractId) {
        if (!caractId) return;
        const itemDom = document.querySelector(`.item-caracteristica[data-id="${caractId}"]`);
        if (!itemDom) return;

        const tieneRechazos = lecturasMemoria.some(l => 
            String(l.caracteristica_id) === String(caractId) && l.resultado === 'rechazada'
        );

        let badge = itemDom.querySelector('.cat-completada');
        if (tieneRechazos) {
            itemDom.classList.add('con-rechazo');
            if (badge) {
                badge.className = 'categoria-badge cat-completada badge-evaluada-rechazo';
                badge.textContent = '✖ EVALUADA (RECHAZO)';
                badge.style.backgroundColor = '';
                badge.style.color = '';
            }
        } else {
            itemDom.classList.remove('con-rechazo');
            if (badge) {
                badge.className = 'categoria-badge cat-completada badge-evaluada-ok';
                badge.textContent = '✔ EVALUADA';
                badge.style.backgroundColor = '';
                badge.style.color = '';
            }
        }
    }

    // Sincronizar estado visual de características evaluadas previamente (tolerancia F5)
    document.querySelectorAll('.item-caracteristica.evaluada').forEach(item => {
        actualizarEstadoRechazoCaracteristica(item.dataset.id);
    });

    let lecturaObjetivoCorregir = null;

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

    // --- PASO 2: SELECCIONAR CARACTERÍSTICA DE LA LISTA O CONSULTAR REGISTRO ---
    if (listaCaracteristicas) {
        listaCaracteristicas.addEventListener('click', function (e) {
            const btnVer = e.target.closest('.btn-ver-tabla-caract');
            const item = e.target.closest('.item-caracteristica');

            // Si el auditor da clic en "Ver tabla" o en una característica ya evaluada, mostramos su registro
            if (btnVer || (item && item.classList.contains('evaluada'))) {
                const targetItem = item || (btnVer ? btnVer.closest('.item-caracteristica') : null);
                if (targetItem) {
                    const cId = targetItem.dataset.id;
                    const cNom = targetItem.dataset.nombre;
                    const cEsp = targetItem.dataset.especificacion || cNom;
                    const cMet = targetItem.dataset.metodo;
                    usuarioCerroPanelManualmente = false;
                    mostrarTablaCaracteristica(cId, cNom, cEsp, cMet);
                }
                return;
            }

            if (item && !item.classList.contains('evaluada')) {
                // Quitar selección a las demás
                document.querySelectorAll('.item-caracteristica').forEach(el => el.classList.remove('seleccionado'));
                item.classList.add('seleccionado');

                // Extraer datos configurados en el dataset HTML
                caractSeleccionada = {
                    id: item.dataset.id,
                    nombre: item.dataset.nombre,
                    especificacion: item.dataset.especificacion || item.dataset.nombre,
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

    // --- PASO 3: INICIAR VERIFICACIÓN (CARGAR EL IFRAME Y DESPLEGAR TABLA DEBAJO) ---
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

            usuarioCerroPanelManualmente = false;

            // Desplegar tarjeta lateral de piezas al lado derecho del listado / marco de verificación
            mostrarTablaCaracteristica(
                caractSeleccionada.id,
                caractSeleccionada.nombre,
                caractSeleccionada.especificacion || caractSeleccionada.nombre,
                caractSeleccionada.metodo
            );

            // Calcular avance previo de lecturas de esta característica
            const conteoPrevio = lecturasMemoria.filter(l => String(l.caracteristica_id) === String(caractSeleccionada.id)).length;

            // EVALUACIÓN: ¿ES MEDIBLE O VISUAL?
            if (caractSeleccionada.categoria === 'MEDIBLE') {
                const muestra = document.getElementById('muestra_medible_val').value || 1;
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&min=${caractSeleccionada.min}&max=${caractSeleccionada.max}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}&conteo_previo=${conteoPrevio}`;

                iframeMedicion.src = urlBaseMedicion + params;
                iframeMedicion.classList.remove('oculto');
            } else {
                const muestra = document.getElementById('muestra_visual_val') ? document.getElementById('muestra_visual_val').value : 1;
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&muestra=${muestra}&metodo=${encodeURIComponent(caractSeleccionada.metodo || 'N/A')}&conteo_previo=${conteoPrevio}`;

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
            
            // Evaluar si esta característica tuvo lecturas rechazadas
            const tieneRechazo = lecturasMemoria.some(l => 
                String(l.caracteristica_id) === String(idEvaluada) && l.resultado === 'rechazada'
            );
            if (tieneRechazo) {
                itemActivo.classList.add('con-rechazo');
            } else {
                itemActivo.classList.remove('con-rechazo');
            }

            // Añadir marca visual de completado y botón de consulta de tabla
            let badgeExistente = itemActivo.querySelector('.cat-completada');
            if (!badgeExistente) {
                badgeExistente = document.createElement('span');
                const badgesWrap = itemActivo.querySelector('.badges-wrap') || itemActivo.querySelector('.item-top');
                if (badgesWrap) {
                    badgesWrap.appendChild(badgeExistente);
                }
            }
            if (tieneRechazo) {
                badgeExistente.className = 'categoria-badge cat-completada badge-evaluada-rechazo';
                badgeExistente.textContent = '✖ EVALUADA (RECHAZO)';
            } else {
                badgeExistente.className = 'categoria-badge cat-completada badge-evaluada-ok';
                badgeExistente.textContent = '✔ EVALUADA';
            }

            let btnVer = itemActivo.querySelector('.btn-ver-tabla-caract');
            if (!btnVer) {
                btnVer = document.createElement('button');
                btnVer.type = 'button';
                btnVer.className = 'btn-ver-tabla-caract';
                btnVer.dataset.id = idEvaluada;
                btnVer.title = 'Ver registro individual de piezas';
                btnVer.textContent = '📋 Ver tabla';

                const badgesWrap = itemActivo.querySelector('.badges-wrap') || itemActivo.querySelector('.item-top');
                if (badgesWrap) {
                    badgesWrap.appendChild(btnVer);
                }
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

    // --- GESTIÓN DINÁMICA DE LA TABLA INDIVIDUAL DE PIEZAS Y ERROR DE DEDO ---
    function crearFilaPiezaHtml(lec) {
        const esRechazada = (lec.resultado || '').toLowerCase() === 'rechazada';
        const esCorregida = Boolean(lec.corregido);

        let badgeHtml = '';
        if (esRechazada) {
            badgeHtml = `<span class="badge-veredicto-pieza pieza-rechazada">✖ Rechazado</span>`;
        } else if (esCorregida) {
            badgeHtml = `<span class="badge-veredicto-pieza pieza-aceptada-corregida">✔ Aceptado (Corregido)</span>`;
        } else {
            badgeHtml = `<span class="badge-veredicto-pieza pieza-aceptada">✔ Aceptado</span>`;
        }

        let accionHtml = '';
        if (esRechazada) {
            accionHtml = `<button type="button" class="btn-corregir-lectura" data-id="${lec.id || ''}" data-caract="${lec.caracteristica_id}" data-pieza="${lec.pieza_num}" data-valor="${lec.valor_capturado}" data-esp="${lec.especificacion || ''}" data-cat="${lec.categoria || 'MEDIBLE'}" title="Corregir error de dedo">✏️ Corregir</button>`;
        } else {
            accionHtml = `<span class="texto-sin-accion">-</span>`;
        }

        const valUpper = String(lec.valor_capturado || '').toUpperCase();
        const valorTexto = (valUpper === 'BUENO' || valUpper === 'MALO') ? valUpper : (lec.valor_capturado || '---');

        return `
            <tr id="fila-pieza-${lec.caracteristica_id}-${lec.pieza_num}" class="fila-pieza ${esRechazada ? 'fila-rechazada' : 'fila-aceptada'}">
                <td class="col-num-pieza">Pieza #${lec.pieza_num}</td>
                <td class="col-esp-pieza">${lec.especificacion || '---'}</td>
                <td class="col-valor-pieza mono">${valorTexto}</td>
                <td class="col-veredicto-pieza">${badgeHtml}</td>
                <td class="col-accion-pieza">${accionHtml}</td>
            </tr>
        `;
    }

    // --- FUNCIÓN RESIZE: ORGANIZACIÓN INTERACTIVA DE ANCHOS DE TARJETA ---
    const STORAGE_KEY_3 = 'aql_card_widths_3';
    const STORAGE_KEY_4 = 'aql_card_widths_4';

    function getVisibleCards() {
        const cards = [
            document.querySelector('.col-izq'),
            document.querySelector('.col-centro'),
            document.getElementById('col-matriz-caracteristicas'),
            document.getElementById('contenedor-tabla-piezas')
        ].filter(Boolean);

        return cards.filter(c => !c.classList.contains('oculto') && getComputedStyle(c).display !== 'none');
    }

    function aplicarAnchosGuardados() {
        if (!cuerpoInspeccion) return;
        const visibles = getVisibleCards();
        const key = visibles.length === 4 ? STORAGE_KEY_4 : STORAGE_KEY_3;
        const saved = sessionStorage.getItem(key);
        if (saved) {
            try {
                const arr = JSON.parse(saved);
                if (Array.isArray(arr) && arr.length === visibles.length) {
                    cuerpoInspeccion.style.gridTemplateColumns = arr.map(f => `${Number(f).toFixed(3)}fr`).join(' ');
                    return;
                }
            } catch (e) {
                console.warn("Error leyendo anchos guardados:", e);
            }
        }
        cuerpoInspeccion.style.gridTemplateColumns = '';
    }

    function abrirPanelTabla() {
        if (!contenedorTablaPiezas) return;
        contenedorTablaPiezas.classList.remove('oculto');
        if (cuerpoInspeccion) cuerpoInspeccion.classList.add('con-panel-lateral');
        if (btnTogglePanelTabla) {
            btnTogglePanelTabla.classList.add('activo');
            btnTogglePanelTabla.innerHTML = '📋 Ocultar Registro';
        }
        const resizer3 = document.getElementById('resizer-card-3');
        if (resizer3) resizer3.classList.remove('oculto');
        aplicarAnchosGuardados();
    }

    function cerrarPanelTabla() {
        if (!contenedorTablaPiezas) return;
        contenedorTablaPiezas.classList.add('oculto');
        if (cuerpoInspeccion) cuerpoInspeccion.classList.remove('con-panel-lateral');
        if (btnTogglePanelTabla) {
            btnTogglePanelTabla.classList.remove('activo');
            btnTogglePanelTabla.innerHTML = '📋 Ver Registro';
        }
        const resizer3 = document.getElementById('resizer-card-3');
        if (resizer3) resizer3.classList.add('oculto');
        aplicarAnchosGuardados();
    }

    function inicializarRedimensionadorTarjetas() {
        if (!cuerpoInspeccion) return;
        const resizers = document.querySelectorAll('.card-resizer-handle');
        if (resizers.length === 0) return;

        resizers.forEach(handle => {
            handle.addEventListener('pointerdown', function (e) {
                if (e.button !== 0) return; // Solo clic principal

                const resizerIdx = parseInt(this.dataset.resizer, 10);
                const visibleCards = getVisibleCards();

                if (resizerIdx >= visibleCards.length - 1) return;

                const leftCard = visibleCards[resizerIdx];
                const rightCard = visibleCards[resizerIdx + 1];
                if (!leftCard || !rightCard) return;

                e.preventDefault();
                this.setPointerCapture(e.pointerId);

                const startX = e.clientX;
                const startWidths = visibleCards.map(c => c.getBoundingClientRect().width);
                const totalWidth = startWidths.reduce((a, b) => a + b, 0);

                // Evitar interferencia con iframes y texto durante el arrastre
                document.querySelectorAll('iframe').forEach(f => f.style.pointerEvents = 'none');
                document.body.style.cursor = 'col-resize';
                document.body.style.userSelect = 'none';
                this.classList.add('arrastrando');
                cuerpoInspeccion.style.transition = 'none';

                const minWidth = 240; // Ancho mínimo ergonómico para cada tarjeta

                function onPointerMove(ev) {
                    const deltaX = ev.clientX - startX;
                    const combined = startWidths[resizerIdx] + startWidths[resizerIdx + 1];
                    let newLeft = startWidths[resizerIdx] + deltaX;
                    let newRight = startWidths[resizerIdx + 1] - deltaX;

                    if (newLeft < minWidth) {
                        newLeft = minWidth;
                        newRight = combined - minWidth;
                    } else if (newRight < minWidth) {
                        newRight = minWidth;
                        newLeft = combined - minWidth;
                    }

                    const nextWidths = [...startWidths];
                    nextWidths[resizerIdx] = newLeft;
                    nextWidths[resizerIdx + 1] = newRight;

                    const frs = nextWidths.map(w => (w / totalWidth) * visibleCards.length);
                    cuerpoInspeccion.style.gridTemplateColumns = frs.map(f => `${f.toFixed(3)}fr`).join(' ');
                }

                function onPointerUp(ev) {
                    handle.releasePointerCapture(ev.pointerId);
                    handle.removeEventListener('pointermove', onPointerMove);
                    handle.removeEventListener('pointerup', onPointerUp);
                    handle.removeEventListener('pointercancel', onPointerUp);

                    handle.classList.remove('arrastrando');
                    document.body.style.cursor = '';
                    document.body.style.userSelect = '';
                    document.querySelectorAll('iframe').forEach(f => f.style.pointerEvents = '');
                    cuerpoInspeccion.style.transition = '';

                    // Guardar anchos proporcionales en sessionStorage
                    const currentWidths = visibleCards.map(c => c.getBoundingClientRect().width);
                    const sum = currentWidths.reduce((a, b) => a + b, 0);
                    if (sum > 0) {
                        const frs = currentWidths.map(w => (w / sum) * visibleCards.length);
                        const key = visibleCards.length === 4 ? STORAGE_KEY_4 : STORAGE_KEY_3;
                        sessionStorage.setItem(key, JSON.stringify(frs));
                    }
                }

                handle.addEventListener('pointermove', onPointerMove);
                handle.addEventListener('pointerup', onPointerUp);
                handle.addEventListener('pointercancel', onPointerUp);
            });

            // Doble clic en cualquier divisor para restablecer simetría perfecta
            handle.addEventListener('dblclick', function (e) {
                e.preventDefault();
                const visibleCards = getVisibleCards();
                const key = visibleCards.length === 4 ? STORAGE_KEY_4 : STORAGE_KEY_3;
                sessionStorage.removeItem(key);

                cuerpoInspeccion.style.transition = 'grid-template-columns 0.3s ease';
                cuerpoInspeccion.style.gridTemplateColumns = '';
            });
        });

        aplicarAnchosGuardados();
    }

    function mostrarTablaCaracteristica(caractId, titulo, especificacion, metodo) {
        if (!contenedorTablaPiezas || !tbodyPiezasDetalle) return;

        if (tablaPiezasTitulo) tablaPiezasTitulo.textContent = titulo ? `Piezas Evaluadas: ${titulo}` : 'Registro de Piezas';
        if (tablaPiezasEsp) tablaPiezasEsp.textContent = especificacion || '';
        if (tablaPiezasMet) tablaPiezasMet.textContent = metodo ? `Método: ${metodo}` : '';

        let filtradas = [];
        if (caractId) {
            filtradas = lecturasMemoria.filter(l => String(l.caracteristica_id) === String(caractId));
        } else {
            filtradas = lecturasMemoria;
        }

        if (tablaPiezasContador) {
            tablaPiezasContador.textContent = `${filtradas.length} pieza${filtradas.length === 1 ? '' : 's'}`;
        }

        if (filtradas.length === 0) {
            tbodyPiezasDetalle.innerHTML = `
                <tr class="fila-vacia">
                    <td colspan="5" class="texto-vacio-tabla">En espera de lecturas... Cada pieza evaluada aparecerá aquí en tiempo real.</td>
                </tr>
            `;
        } else {
            tbodyPiezasDetalle.innerHTML = filtradas.map(crearFilaPiezaHtml).join('');
        }

        abrirPanelTabla();
    }

    window.registrarLecturaEnTabla = function (lectura) {
        if (!lectura) return;

        // Sincronizar memoria de la sesión
        const idx = lecturasMemoria.findIndex(l => String(l.caracteristica_id) === String(lectura.caracteristica_id) && String(l.pieza_num) === String(lectura.pieza_num));
        if (idx >= 0) {
            lecturasMemoria[idx] = lectura;
        } else {
            lecturasMemoria.push(lectura);
        }

        if (!contenedorTablaPiezas || !tbodyPiezasDetalle) return;

        const filaVacia = tbodyPiezasDetalle.querySelector('.fila-vacia');
        if (filaVacia) filaVacia.remove();

        const idFila = `fila-pieza-${lectura.caracteristica_id}-${lectura.pieza_num}`;
        const filaExistente = document.getElementById(idFila);
        const htmlNuevaFila = crearFilaPiezaHtml(lectura);

        if (filaExistente) {
            filaExistente.outerHTML = htmlNuevaFila;
        } else {
            tbodyPiezasDetalle.insertAdjacentHTML('beforeend', htmlNuevaFila);
        }

        const totalCaract = lecturasMemoria.filter(l => String(l.caracteristica_id) === String(lectura.caracteristica_id)).length;
        if (tablaPiezasContador) {
            tablaPiezasContador.textContent = `${totalCaract} pieza${totalCaract === 1 ? '' : 's'}`;
        }

        const scrollBox = contenedorTablaPiezas.querySelector('.tabla-piezas-scroll');
        if (scrollBox) scrollBox.scrollTop = scrollBox.scrollHeight;

        if (!usuarioCerroPanelManualmente) {
            abrirPanelTabla();
        }
    };

    // Escuchar notificaciones desde iframes vía postMessage
    window.addEventListener('message', function (event) {
        if (event.data && event.data.tipo === 'REGISTRAR_LECTURA' && event.data.lectura) {
            if (typeof window.registrarLecturaEnTabla === 'function') {
                window.registrarLecturaEnTabla(event.data.lectura);
            }
        }
    });

    if (btnCerrarTablaPiezas) {
        btnCerrarTablaPiezas.addEventListener('click', function () {
            usuarioCerroPanelManualmente = true;
            cerrarPanelTabla();
        });
    }

    if (btnTogglePanelTabla) {
        btnTogglePanelTabla.addEventListener('click', function () {
            if (!contenedorTablaPiezas) return;
            if (contenedorTablaPiezas.classList.contains('oculto')) {
                usuarioCerroPanelManualmente = false;
                if (caractSeleccionada) {
                    mostrarTablaCaracteristica(caractSeleccionada.id, caractSeleccionada.nombre, caractSeleccionada.especificacion, caractSeleccionada.metodo);
                } else {
                    const primerEvaluada = document.querySelector('.item-caracteristica.evaluada');
                    if (primerEvaluada) {
                        mostrarTablaCaracteristica(primerEvaluada.dataset.id, primerEvaluada.dataset.nombre, primerEvaluada.dataset.especificacion, primerEvaluada.dataset.metodo);
                    } else if (lecturasMemoria.length > 0) {
                        const ult = lecturasMemoria[lecturasMemoria.length - 1];
                        mostrarTablaCaracteristica(ult.caracteristica_id, ult.especificacion, ult.especificacion, '');
                    } else {
                        mostrarTablaCaracteristica(null, 'Registro de Piezas', '', '');
                    }
                }
            } else {
                usuarioCerroPanelManualmente = true;
                cerrarPanelTabla();
            }
        });
    }

    // Modal de corrección por error de dedo
    if (tbodyPiezasDetalle) {
        tbodyPiezasDetalle.addEventListener('click', function (e) {
            const btn = e.target.closest('.btn-corregir-lectura');
            if (!btn) return;

            lecturaObjetivoCorregir = {
                id: btn.dataset.id,
                caractId: btn.dataset.caract,
                piezaNum: btn.dataset.pieza,
                valor: btn.dataset.valor,
                esp: btn.dataset.esp,
                cat: (btn.dataset.cat || 'MEDIBLE').toUpperCase()
            };

            if (corregirPiezaNum) corregirPiezaNum.textContent = `Pieza #${lecturaObjetivoCorregir.piezaNum}`;
            if (corregirPiezaEsp) corregirPiezaEsp.textContent = lecturaObjetivoCorregir.esp || '---';
            if (corregirPiezaPrevia) corregirPiezaPrevia.textContent = lecturaObjetivoCorregir.valor;
            if (alertaErrorCorregir) {
                alertaErrorCorregir.classList.add('oculto');
                alertaErrorCorregir.textContent = '';
            }

            if (lecturaObjetivoCorregir.cat === 'MEDIBLE') {
                if (inputNuevoValorCorregir) {
                    inputNuevoValorCorregir.classList.remove('oculto');
                    inputNuevoValorCorregir.value = '';
                    setTimeout(() => inputNuevoValorCorregir.focus(), 120);
                }
                if (wrapOpcionesVisual) wrapOpcionesVisual.classList.add('oculto');
                if (btnConfirmarCorregir) btnConfirmarCorregir.classList.remove('oculto');
            } else {
                if (inputNuevoValorCorregir) inputNuevoValorCorregir.classList.add('oculto');
                if (wrapOpcionesVisual) wrapOpcionesVisual.classList.remove('oculto');
                if (btnConfirmarCorregir) btnConfirmarCorregir.classList.add('oculto');
            }

            if (modalCorregir) modalCorregir.classList.remove('oculto');
        });
    }

    function cerrarModalCorregir() {
        if (modalCorregir) modalCorregir.classList.add('oculto');
        lecturaObjetivoCorregir = null;
        if (inputNuevoValorCorregir) inputNuevoValorCorregir.value = '';
        if (alertaErrorCorregir) alertaErrorCorregir.classList.add('oculto');
    }

    if (btnCancelarCorregir) {
        btnCancelarCorregir.addEventListener('click', cerrarModalCorregir);
    }

    function enviarCorreccion(nuevoValor) {
        if (!lecturaObjetivoCorregir || !urlCorregir) return;

        const valTrim = String(nuevoValor || '').trim();
        if (!valTrim) {
            if (alertaErrorCorregir) {
                alertaErrorCorregir.textContent = 'Ingrese el valor de la lectura.';
                alertaErrorCorregir.classList.remove('oculto');
            }
            return;
        }

        if (lecturaObjetivoCorregir.cat === 'MEDIBLE' && isNaN(parseFloat(valTrim))) {
            if (alertaErrorCorregir) {
                alertaErrorCorregir.textContent = 'Debe ingresar un número válido.';
                alertaErrorCorregir.classList.remove('oculto');
            }
            return;
        }

        const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        const fd = new FormData();
        fd.append('id_principal', idPrincipal);
        fd.append('caracteristica_id', lecturaObjetivoCorregir.caractId);
        fd.append('pieza_num', lecturaObjetivoCorregir.piezaNum);
        fd.append('lectura_id', lecturaObjetivoCorregir.id || '');
        fd.append('nuevo_valor', valTrim);

        if (btnConfirmarCorregir) btnConfirmarCorregir.disabled = true;

        fetch(urlCorregir, {
            method: 'POST',
            body: fd,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken
            }
        })
        .then(res => res.json())
        .then(data => {
            if (btnConfirmarCorregir) btnConfirmarCorregir.disabled = false;

            if (data.status === 'success') {
                // Actualizar memoria local
                const idx = lecturasMemoria.findIndex(l => String(l.caracteristica_id) === String(lecturaObjetivoCorregir.caractId) && String(l.pieza_num) === String(lecturaObjetivoCorregir.piezaNum));
                if (idx >= 0) {
                    lecturasMemoria[idx].valor_capturado = data.nuevo_valor;
                    lecturasMemoria[idx].resultado = data.resultado;
                    lecturasMemoria[idx].corregido = true;
                }

                // Actualizar fila en la tabla del DOM
                const idFila = `fila-pieza-${lecturaObjetivoCorregir.caractId}-${lecturaObjetivoCorregir.piezaNum}`;
                const filaDom = document.getElementById(idFila);
                if (filaDom && idx >= 0) {
                    filaDom.outerHTML = crearFilaPiezaHtml(lecturasMemoria[idx]);
                }

                // Sincronizar contadores de la estación
                window.actualizarContadores(data.malos_medibles, data.malos_visuales);

                // Actualizar estado visual de la característica (línea lateral roja vs verde y badge)
                actualizarEstadoRechazoCaracteristica(lecturaObjetivoCorregir.caractId);

                const piezaNumCorregida = lecturaObjetivoCorregir.piezaNum;
                cerrarModalCorregir();

                if (data.descontado) {
                    alert(`✔ Corrección aplicada: Pieza #${piezaNumCorregida} ahora está ACEPTADA.\nEl defecto ha sido descontado de los contadores.`);
                } else if (data.resultado === 'rechazada') {
                    alert(`⚠️ Advertencia: El nuevo valor (${data.nuevo_valor}) sigue fuera de límites. La pieza continúa RECHAZADA.`);
                }
            } else {
                if (alertaErrorCorregir) {
                    alertaErrorCorregir.textContent = data.message || 'Error al aplicar corrección.';
                    alertaErrorCorregir.classList.remove('oculto');
                }
            }
        })
        .catch(err => {
            if (btnConfirmarCorregir) btnConfirmarCorregir.disabled = false;
            console.error('Error al corregir lectura:', err);
            if (alertaErrorCorregir) {
                alertaErrorCorregir.textContent = 'Ocurrió un error al procesar la solicitud.';
                alertaErrorCorregir.classList.remove('oculto');
            }
        });
    }

    if (btnConfirmarCorregir) {
        btnConfirmarCorregir.addEventListener('click', function () {
            if (lecturaObjetivoCorregir && lecturaObjetivoCorregir.cat === 'MEDIBLE') {
                enviarCorreccion(inputNuevoValorCorregir ? inputNuevoValorCorregir.value : '');
            }
        });
    }

    if (inputNuevoValorCorregir) {
        inputNuevoValorCorregir.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                enviarCorreccion(inputNuevoValorCorregir.value);
            }
        });
    }

    if (btnVisBueno) {
        btnVisBueno.addEventListener('click', function () {
            enviarCorreccion('bueno');
        });
    }

    if (btnVisMalo) {
        btnVisMalo.addEventListener('click', function () {
            enviarCorreccion('malo');
        });
    }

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

    // Inicializar resizers interactivos entre tarjetas para organización a lo ancho
    inicializarRedimensionadorTarjetas();
});
;
