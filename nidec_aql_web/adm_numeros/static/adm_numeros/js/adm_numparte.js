/**
 * ==========================================================================
 * LÓGICA DE ADMINISTRACIÓN DE NÚMEROS DE PARTE - NIDEC AQL
 * Vanilla JavaScript
 * ==========================================================================
 */

const API_BASE = '/adm-numeros/api/';

document.addEventListener('DOMContentLoaded', function () {
    // Inicializar componentes al cargar el DOM
    inicializarEventos();
    cargarListaNPs();
    cargarListaHerramientas();
    toggleSkipLotCampos();
    
    // Si la tabla está vacía al inicio, agregar una fila vacía para facilidad de captura
    const tbody = document.getElementById('tbody-caracteristicas');
    if (tbody && tbody.children.length === 0) {
        agregarFilaCaracteristica();
    }
});

/**
 * Inicializa listeners de eventos principales
 */
function inicializarEventos() {
    const inputBuscarNP = document.getElementById('buscar_num_parte');
    const selectBuscarProv = document.getElementById('buscar_proveedor');

    // Inicializar botón para abrir dibujo técnico (PDF)
    inicializarBotonDibujo();

    // Al teclear o seleccionar un N.P. en el buscador, actualizar lista de proveedores disponibles
    if (inputBuscarNP) {
        inputBuscarNP.addEventListener('change', function () {
            const np = this.value.trim();
            if (np) {
                cargarProveedoresPorNP(np);
            }
        });

        // Permitir presionar Enter para cargar inmediatamente
        inputBuscarNP.addEventListener('keypress', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                cargarDatosNP();
            }
        });
    }

    // Al cambiar de proveedor, sincronizar con el formulario si ya hay un NP cargado
    if (selectBuscarProv) {
        selectBuscarProv.addEventListener('change', function () {
            if (inputBuscarNP && inputBuscarNP.value.trim() && this.value) {
                cargarDatosNP();
            }
        });
    }
}

/**
 * 1. FUNCIÓN: cargarDatosNP()
 * Obtiene el Número de Parte y Proveedor tecleados y hace un fetch GET a Django
 * para traer todos los datos (ECO, AQL, Skip Lot y Características) y poblar las tarjetas.
 */
function cargarDatosNP(silencioso = false) {
    const inputBuscarNP = document.getElementById('buscar_num_parte');
    const selectBuscarProv = document.getElementById('buscar_proveedor');

    const np = inputBuscarNP ? inputBuscarNP.value.trim() : '';
    const prov = selectBuscarProv ? selectBuscarProv.value.trim() : '';

    if (!np) {
        mostrarNotificacion('Por favor ingrese un Número de Parte para buscar.', 'error');
        if (inputBuscarNP) inputBuscarNP.focus();
        return;
    }

    // Indicador visual de carga
    const btnCargar = document.getElementById('btn-cargar-np');
    const textoOriginalBtn = btnCargar ? btnCargar.innerHTML : '';
    if (btnCargar) {
        btnCargar.disabled = true;
        btnCargar.innerHTML = 'Cargando...';
    }

    const url = `${API_BASE}detalles-np/?np=${encodeURIComponent(np)}&prov=${encodeURIComponent(prov)}`;

    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error(`Error en la respuesta del servidor: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (btnCargar) {
                btnCargar.disabled = false;
                btnCargar.innerHTML = textoOriginalBtn;
            }

            // Validar si encontramos registros o si es un NP nuevo
            const existeRegistro = data.encontrado !== false && (data.descripcion || data.num_parte || (data.caracteristicas && data.caracteristicas.length > 0));

            // Sincronizar Tarjeta 1: General y ECO
            document.getElementById('np_general').value = data.num_parte || np;
            document.getElementById('proveedor_general').value = data.proveedor || prov;
            document.getElementById('descripcion').value = data.descripcion || '';
            document.getElementById('eco').value = (data.eco !== null && data.eco !== undefined) ? data.eco : '';

            // Sincronizar número de parte en el botón de dibujo
            const btnDibujo = document.getElementById('btn-dibujo');
            if (btnDibujo) {
                btnDibujo.dataset.numParte = data.num_parte || np;
            }

            // Sincronizar Tarjeta 2: AQL
            const selectAqlMedible = document.getElementById('aql_medible');
            const selectAqlVisual = document.getElementById('aql_visual');
            
            if (selectAqlMedible) {
                selectAqlMedible.value = (data.aql_medible !== null && data.aql_medible !== undefined && data.aql_medible !== '') 
                    ? parseFloat(data.aql_medible).toFixed(3) 
                    : '';
            }
            if (selectAqlVisual) {
                selectAqlVisual.value = (data.aql_visual !== null && data.aql_visual !== undefined && data.aql_visual !== '') 
                    ? parseFloat(data.aql_visual).toFixed(3) 
                    : '';
            }
            if (typeof actualizarResaltadoAql === 'function') {
                actualizarResaltadoAql();
            }

            // Sincronizar Tarjeta 3: Reglas de Skip Lot (ISO 2859-3)
            const chkSkipLot = document.getElementById('skip_lot_habilitado');
            const inputMetaLotes = document.getElementById('meta_lotes_aprobados');
            const inputMetaPiezas = document.getElementById('meta_piezas_acumuladas');
            const selectEstado = document.getElementById('estado_skiplot');
            const selectFrecuencia = document.getElementById('frecuencia_auditoria');

            if (chkSkipLot) {
                chkSkipLot.checked = Boolean(data.skip_lot_habilitado);
            }
            if (inputMetaLotes) {
                const mlVal = (data.meta_lotes_aprobados !== null && data.meta_lotes_aprobados !== undefined)
                    ? data.meta_lotes_aprobados
                    : (data.meta_lotes || 10);
                inputMetaLotes.value = mlVal;
            }
            if (inputMetaPiezas) {
                const mpVal = (data.meta_piezas_acumuladas !== null && data.meta_piezas_acumuladas !== undefined)
                    ? data.meta_piezas_acumuladas
                    : (data.umbral_calificacion || 100);
                inputMetaPiezas.value = mpVal;
            }
            if (selectEstado) {
                selectEstado.value = data.estado_skiplot || 'CALIFICANDO';
            }
            if (selectFrecuencia) {
                const fVal = (data.frecuencia_auditoria !== null && data.frecuencia_auditoria !== undefined)
                    ? parseFloat(data.frecuencia_auditoria).toFixed(4)
                    : '0.2000';
                selectFrecuencia.value = fVal;
                if (!selectFrecuencia.value) selectFrecuencia.value = '0.2000';
            }

            // Guardar contadores actuales para reactividad en interfaz
            window._ultimoLotesAprobados = data.lotes_consecutivos_aprobados || 0;
            window._ultimasMuestrasVisuales = data.muestras_acumuladas_visual || 0;

            actualizarMetasUI();
            actualizarBadgeEstadoUI(data.estado_skiplot || 'CALIFICANDO');
            toggleSkipLotCampos();

            // Sincronizar Tarjeta 4: Características
            const listaCaract = data.caracteristicas || data.caracteristicas_prov || [];
            poblarTablaCaracteristicas(listaCaract);

            // Actualizar etiqueta de estado
            const lblEstado = document.getElementById('estado-edicion');
            if (lblEstado) {
                if (existeRegistro) {
                    lblEstado.textContent = `Modo: Editando N.P. [${data.num_parte || np}]`;
                    lblEstado.classList.add('activo');
                    if (!silencioso) {
                        mostrarNotificacion(`Datos cargados correctamente para ${np}`, 'success');
                    }
                } else {
                    lblEstado.textContent = `Modo: Nuevo Registro [${np}]`;
                    lblEstado.classList.remove('activo');
                    if (!silencioso) {
                        mostrarNotificacion(`Número de parte no registrado previamente. Puede capturarlo como nuevo.`, 'info');
                    }
                }
            }
        })
        .catch(error => {
            console.error('Error al cargar datos:', error);
            if (btnCargar) {
                btnCargar.disabled = false;
                btnCargar.innerHTML = textoOriginalBtn;
            }
            mostrarNotificacion('No fue posible consultar el Número de Parte. Intente nuevamente.', 'error');
        });
}

/**
 * 2. FUNCIÓN: guardarConfiguracion(event)
 * Previene el submit por defecto, recopila la totalidad de datos de las 4 tarjetas
 * en un objeto JSON unificado y realiza una petición POST/PUT a Django.
 */
function guardarConfiguracion(event) {
    if (event) event.preventDefault();

    // Validaciones básicas de campos obligatorios
    const npInput = document.getElementById('np_general');
    const provInput = document.getElementById('proveedor_general');
    const numParte = npInput ? npInput.value.trim() : '';
    const proveedor = provInput ? provInput.value.trim() : '';

    if (!numParte) {
        mostrarNotificacion('El Número de Parte es obligatorio.', 'error');
        if (npInput) npInput.focus();
        return;
    }

    if (!proveedor) {
        mostrarNotificacion('El Proveedor es obligatorio para registrar o actualizar el componente.', 'error');
        if (provInput) provInput.focus();
        return;
    }

    // Recolectar datos de las 4 tarjetas en un solo objeto JSON unificado
    const descripcion = document.getElementById('descripcion').value.trim();
    const ecoVal = document.getElementById('eco').value.trim();
    const aqlMedible = document.getElementById('aql_medible').value;
    const aqlVisual = document.getElementById('aql_visual').value;

    const skipLotHabilitado = document.getElementById('skip_lot_habilitado').checked;
    const inpMetaLotes = document.getElementById('meta_lotes_aprobados');
    const inpMetaPiezas = document.getElementById('meta_piezas_acumuladas');

    let metaLotesNum = 10;
    let metaPiezasNum = 100;

    if (skipLotHabilitado) {
        metaLotesNum = inpMetaLotes ? parseInt(inpMetaLotes.value.trim(), 10) : NaN;
        metaPiezasNum = inpMetaPiezas ? parseInt(inpMetaPiezas.value.trim(), 10) : NaN;

        if (isNaN(metaLotesNum) || metaLotesNum < 10 || metaLotesNum > 30) {
            mostrarNotificacion('La Meta de lotes debe ser un número entero entre 10 y 30 lotes aprobados.', 'error');
            if (inpMetaLotes) inpMetaLotes.focus();
            return;
        }

        if (isNaN(metaPiezasNum) || metaPiezasNum < 50 || metaPiezasNum > 200) {
            mostrarNotificacion('La Meta de piezas debe ser un número entero entre 50 y 200 piezas físicas acumuladas.', 'error');
            if (inpMetaPiezas) inpMetaPiezas.focus();
            return;
        }
    }

    // Recolectar lista dinámica de características
    const caracteristicasArray = recolectarDatosTablaCaracteristicas();

    const payload = {
        num_parte: numParte,
        proveedor: proveedor,
        descripcion: descripcion,
        eco: ecoVal !== '' ? parseInt(ecoVal, 10) : null,
        aql_medible: aqlMedible !== '' ? parseFloat(aqlMedible) : null,
        aql_visual: aqlVisual !== '' ? parseFloat(aqlVisual) : null,
        // Reglas de Skip Lot (ISO 2859-3 parametrizables)
        skip_lot_habilitado: skipLotHabilitado,
        meta_lotes_aprobados: skipLotHabilitado ? metaLotesNum : 10,
        meta_piezas_acumuladas: skipLotHabilitado ? metaPiezasNum : 100,
        estado_skiplot: document.getElementById('estado_skiplot') ? document.getElementById('estado_skiplot').value : 'CALIFICANDO',
        frecuencia_auditoria: document.getElementById('frecuencia_auditoria') ? parseFloat(document.getElementById('frecuencia_auditoria').value) : 0.2000,
        frecuencia_auditoria_limite: document.getElementById('frecuencia_auditoria') ? parseFloat(document.getElementById('frecuencia_auditoria').value) : 0.2000,
        // Compatibilidad con columnas existentes de BD
        meta_lotes: skipLotHabilitado ? metaLotesNum : 10,
        lotes_saltar: 3,
        // Características de calidad
        caracteristicas: caracteristicasArray
    };

    // Indicador visual en botón de guardar
    const btnGuardar = document.getElementById('btn-guardar-cambios');
    const textoOriginal = btnGuardar ? btnGuardar.innerHTML : '';
    if (btnGuardar) {
        btnGuardar.disabled = true;
        btnGuardar.innerHTML = 'Guardando...';
    }

    // Petición fetch a la vista Django
    fetch(`${API_BASE}guardar-np/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify(payload)
    })
    .then(response => {
        if (!response.ok) {
            return response.json().then(errData => {
                throw new Error(errData.error || `Error HTTP ${response.status}`);
            });
        }
        return response.json();
    })
    .then(result => {
        if (btnGuardar) {
            btnGuardar.disabled = false;
            btnGuardar.innerHTML = textoOriginal;
        }

        if (result.success) {
            mostrarNotificacion('¡Configuración guardada exitosamente!', 'success');
            // Actualizar lista de autocompletado y estado
            cargarListaNPs();
            cargarListaHerramientas();
            cargarProveedoresPorNP(numParte);
            const lblEstado = document.getElementById('estado-edicion');
            if (lblEstado) {
                lblEstado.textContent = `Modo: Registrado [${numParte}]`;
                lblEstado.classList.add('activo');
            }
        } else {
            mostrarNotificacion('Error al guardar: ' + (result.error || 'Ocurrió un error inesperado'), 'error');
        }
    })
    .catch(error => {
        console.error('Error al guardar configuración:', error);
        if (btnGuardar) {
            btnGuardar.disabled = false;
            btnGuardar.innerHTML = textoOriginal;
        }
        mostrarNotificacion('No se pudo guardar la configuración. Verifique los datos o intente nuevamente.', 'error');
    });
}

/**
 * 3. GESTIÓN DINÁMICA DE LA TABLA DE CARACTERÍSTICAS
 */

/**
 * Agrega una nueva fila de característica a la tabla
 * @param {Object|null} item - Datos preexistentes de la característica
 */
function agregarFilaCaracteristica(item = null) {
    const tbody = document.getElementById('tbody-caracteristicas');
    if (!tbody) return;

    // Remover mensaje de "sin características" si existe
    const filaMensaje = tbody.querySelector('.fila-vacia-mensaje');
    if (filaMensaje) filaMensaje.remove();

    const numeroFila = tbody.children.length + 1;
    const tr = document.createElement('tr');

    const caractVal = item ? (item.caracteristica || '') : '';
    const masVal = item ? (item.mas !== null && item.mas !== undefined ? item.mas : '') : '';
    const menosVal = item ? (item.menos !== null && item.menos !== undefined ? item.menos : '') : '';
    const metVal = item ? (item.met_inspeccion || '') : '';
    const catVal = item ? (item.categoria || 'MEDIBLE') : 'MEDIBLE';

    tr.innerHTML = `
        <td class="col-indice" style="text-align: center; font-weight: bold; color: #64748b;">${numeroFila}</td>
        <td>
            <input type="text" class="tabla-input inp-caract" value="${escapeHtml(caractVal)}" placeholder="Ej. Diámetro exterior, Longitud...">
        </td>
        <td>
            <input type="text" class="tabla-input inp-mas" value="${escapeHtml(masVal)}" placeholder="+0.005">
        </td>
        <td>
            <input type="text" class="tabla-input inp-menos" value="${escapeHtml(menosVal)}" placeholder="-0.005">
        </td>
        <td>
            <input type="text" 
                   list="dl_herramientas" 
                   class="tabla-input inp-met input-uppercase" 
                   value="${escapeHtml(metVal ? metVal.toUpperCase() : '')}" 
                   placeholder="Escriba o seleccione..." 
                   autocomplete="off"
                   oninput="this.value = this.value.toUpperCase()">
        </td>
        <td>
            <select class="tabla-select inp-cat">
                <option value="MEDIBLE" ${catVal === 'MEDIBLE' ? 'selected' : ''}>MEDIBLE</option>
                <option value="VISUAL" ${catVal === 'VISUAL' ? 'selected' : ''}>VISUAL</option>
                <option value="ESPECIFICACION" ${catVal === 'ESPECIFICACION' ? 'selected' : ''}>ESPECIFICACIÓN</option>
            </select>
        </td>
        <td style="text-align: center;">
            <button type="button" class="btn-eliminar-fila" title="Eliminar fila" onclick="eliminarFilaCaracteristica(this)">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="3 6 5 6 21 6"></polyline>
                    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                </svg>
            </button>
        </td>
    `;

    tbody.appendChild(tr);

    // Autoenfocar el input de característica si es una fila nueva manual
    if (!item) {
        const nuevoInput = tr.querySelector('.inp-caract');
        if (nuevoInput) nuevoInput.focus();
    }
}

/**
 * Elimina una fila específica de la tabla de características
 * @param {HTMLElement} btn - Botón presionado
 */
function eliminarFilaCaracteristica(btn) {
    const tr = btn.closest('tr');
    if (!tr) return;

    const tbody = tr.parentElement;
    tr.remove();

    // Reindexar filas
    actualizarNumerosDeFila();

    // Si no quedaron filas, mostrar mensaje informativo o una vacía
    if (tbody.children.length === 0) {
        agregarFilaCaracteristica();
    }
}

/**
 * Actualiza los números correlativos (#) de la tabla de características
 */
function actualizarNumerosDeFila() {
    const tbody = document.getElementById('tbody-caracteristicas');
    if (!tbody) return;

    Array.from(tbody.children).forEach((tr, index) => {
        const celdaIndice = tr.querySelector('.col-indice');
        if (celdaIndice) {
            celdaIndice.textContent = index + 1;
        }
    });
}

/**
 * Limpia y puebla la tabla de características con una lista de datos
 * @param {Array} lista - Array de objetos de características
 */
function poblarTablaCaracteristicas(lista) {
    const tbody = document.getElementById('tbody-caracteristicas');
    if (!tbody) return;

    tbody.innerHTML = '';

    if (lista && Array.isArray(lista) && lista.length > 0) {
        lista.forEach(item => {
            agregarFilaCaracteristica(item);
        });
    } else {
        // Al menos una fila lista para capturar
        agregarFilaCaracteristica();
    }
}

/**
 * Recolecta todas las características válidas de la tabla
 * @returns {Array} Lista de características formateadas
 */
function recolectarDatosTablaCaracteristicas() {
    const caracteristicas = [];
    const filas = document.querySelectorAll('#tbody-caracteristicas tr');

    filas.forEach(tr => {
        const inpCaract = tr.querySelector('.inp-caract');
        const inpMas = tr.querySelector('.inp-mas');
        const inpMenos = tr.querySelector('.inp-menos');
        const inpMet = tr.querySelector('.inp-met');
        const inpCat = tr.querySelector('.inp-cat');

        if (inpCaract && inpCaract.value.trim() !== '') {
            caracteristicas.push({
                caracteristica: inpCaract.value.trim(),
                mas: inpMas ? inpMas.value.trim() : '',
                menos: inpMenos ? inpMenos.value.trim() : '',
                met_inspeccion: inpMet ? inpMet.value.trim().toUpperCase() : '',
                categoria: inpCat ? inpCat.value : 'MEDIBLE'
            });
        }
    });

    return caracteristicas;
}

/**
 * 4. FUNCIONALIDADES AUXILIARES Y REGLAS DE NEGOCIO
 */

/**
 * Activa o desactiva visualmente los inputs de Skip Lot según el checkbox
 */
function toggleSkipLotCampos() {
    const chk = document.getElementById('skip_lot_habilitado');
    const contenedor = document.getElementById('contenedor-campos-skiplot');
    const banner = document.getElementById('skiplot-metrics-banner');
    const metaLotes = document.getElementById('meta_lotes_aprobados');
    const metaPiezas = document.getElementById('meta_piezas_acumuladas');
    const estado = document.getElementById('estado_skiplot');
    const freq = document.getElementById('frecuencia_auditoria');

    const activo = chk ? chk.checked : false;

    if (contenedor) {
        if (activo) {
            contenedor.classList.remove('deshabilitado');
        } else {
            contenedor.classList.add('deshabilitado');
        }
    }
    if (banner) {
        if (activo) {
            banner.classList.remove('deshabilitado');
        } else {
            banner.classList.add('deshabilitado');
        }
    }

    if (metaLotes) metaLotes.disabled = !activo;
    if (metaPiezas) metaPiezas.disabled = !activo;
    if (estado) estado.disabled = !activo;
    if (freq) freq.disabled = !activo;
}

/**
 * Actualiza en vivo las métricas del banner reactivamente al editar los umbrales
 */
function actualizarMetasUI() {
    const inputMetaLotes = document.getElementById('meta_lotes_aprobados');
    const inputMetaPiezas = document.getElementById('meta_piezas_acumuladas');
    const selectEstado = document.getElementById('estado_skiplot');
    const estado = selectEstado ? selectEstado.value : 'CALIFICANDO';

    const racha = window._ultimoLotesAprobados || 0;
    const metaRacha = (estado === 'INTERRUMPIDO') 
        ? 4 
        : (inputMetaLotes && inputMetaLotes.value ? parseInt(inputMetaLotes.value, 10) || 10 : 10);

    const muestras = window._ultimasMuestrasVisuales || 0;
    const umbralPiezas = (inputMetaPiezas && inputMetaPiezas.value) 
        ? parseInt(inputMetaPiezas.value, 10) || 100 
        : 100;

    const elRacha = document.getElementById('metric-racha-skiplot');
    if (elRacha) elRacha.textContent = `${racha} / ${metaRacha} lotes`;

    const elMuestras = document.getElementById('metric-muestras-skiplot');
    if (elMuestras) elMuestras.textContent = `${muestras} / ${umbralPiezas} piezas`;
}

function actualizarBadgeEstadoUI(estadoForzado = null) {
    const selectEstado = document.getElementById('estado_skiplot');
    const badge = document.getElementById('badge-estado-skiplot');
    if (!badge) return;

    const estado = estadoForzado || (selectEstado ? selectEstado.value : 'CALIFICANDO');
    badge.className = 'badge-skiplot';

    if (estado === 'SKIP_LOT') {
        badge.classList.add('badge-skiplot-activo');
        badge.textContent = 'SKIP_LOT (Salteo Activo)';
    } else if (estado === 'INTERRUMPIDO') {
        badge.classList.add('badge-interrumpido');
        badge.textContent = 'INTERRUMPIDO (Penalizado)';
    } else {
        badge.classList.add('badge-calificando');
        badge.textContent = 'CALIFICANDO (Lote a Lote)';
    }
}

/**
 * Carga la lista global de Números de Parte en el Datalist para autocompletado
 */
function cargarListaNPs() {
    fetch(`${API_BASE}nps/`)
        .then(response => response.json())
        .then(data => {
            const dl = document.getElementById('dl_nps');
            if (!dl) return;
            dl.innerHTML = '';

            if (data.nps && Array.isArray(data.nps)) {
                data.nps.forEach(np => {
                    if (np) {
                        const opt = document.createElement('option');
                        opt.value = np;
                        dl.appendChild(opt);
                    }
                });
            }
        })
        .catch(err => console.error('Error al cargar lista de N.P. para autocompletado:', err));
}

/**
 * Carga la lista de herramientas de medición en el datalist para el método de inspección
 */
function cargarListaHerramientas() {
    fetch(`${API_BASE}herramientas/`)
        .then(response => response.json())
        .then(data => {
            const dl = document.getElementById('dl_herramientas');
            if (!dl || !data.herramientas || !Array.isArray(data.herramientas)) return;
            dl.innerHTML = '';
            data.herramientas.forEach(h => {
                if (h) {
                    const opt = document.createElement('option');
                    opt.value = h.toUpperCase();
                    dl.appendChild(opt);
                }
            });
        })
        .catch(err => console.error('Error al cargar lista de herramientas de medición:', err));
}

/**
 * Carga los proveedores asociados a un Número de Parte específico
 * @param {string} np - Número de parte
 */
function cargarProveedoresPorNP(np) {
    const selectProv = document.getElementById('buscar_proveedor');
    if (!selectProv || !np) return;

    fetch(`${API_BASE}proveedores/?np=${encodeURIComponent(np)}`)
        .then(response => response.json())
        .then(data => {
            selectProv.innerHTML = '<option value="">-- Todos / Sin asignar --</option>';
            if (data.proveedores && Array.isArray(data.proveedores)) {
                data.proveedores.forEach(prov => {
                    if (prov) {
                        const opt = document.createElement('option');
                        opt.value = prov;
                        opt.textContent = prov;
                        selectProv.appendChild(opt);
                    }
                });

                // Si solo hay un proveedor, seleccionarlo automáticamente
                if (data.proveedores.length === 1) {
                    selectProv.value = data.proveedores[0];
                }
            }
        })
        .catch(err => console.error('Error al cargar proveedores:', err));
}

/**
 * Limpia todos los campos del formulario y restablece el estado
 */
function limpiarFormulario() {
    const form = document.getElementById('form-numparte');
    if (form) form.reset();

    const buscarNP = document.getElementById('buscar_num_parte');
    if (buscarNP) buscarNP.value = '';

    const buscarProv = document.getElementById('buscar_proveedor');
    if (buscarProv) buscarProv.innerHTML = '<option value="">-- Todos / Sin asignar --</option>';

    const lblEstado = document.getElementById('estado-edicion');
    if (lblEstado) {
        lblEstado.textContent = 'Modo: Esperando selección';
        lblEstado.classList.remove('activo');
    }

    // Restablecer botón de dibujo
    const btnDibujo = document.getElementById('btn-dibujo');
    if (btnDibujo) {
        delete btnDibujo.dataset.numParte;
    }

    // Vaciar y reiniciar tabla de características con una fila
    poblarTablaCaracteristicas([]);

    // Restablecer Skip Lot
    toggleSkipLotCampos();

    // Restablecer AQL y tabla interactiva si el módulo está cargado
    if (typeof fijarObjetivoAql === 'function') {
        fijarObjetivoAql('medible');
    }
    if (typeof actualizarResaltadoAql === 'function') {
        actualizarResaltadoAql();
    }

    mostrarNotificacion('Formulario reiniciado para nueva captura.', 'info');
    if (buscarNP) buscarNP.focus();
}

/**
 * Elimina únicamente el proveedor actual de la tabla tblrec_partprov sin borrar el Número de Parte
 */
function eliminarProveedor() {
    const npGeneral = document.getElementById('np_general');
    const npBuscar = document.getElementById('buscar_num_parte');
    const provGeneral = document.getElementById('proveedor_general');
    const provBuscar = document.getElementById('buscar_proveedor');

    const np = (npGeneral && npGeneral.value.trim()) ? npGeneral.value.trim() : (npBuscar ? npBuscar.value.trim() : '');
    const prov = (provGeneral && provGeneral.value.trim()) ? provGeneral.value.trim() : (provBuscar ? provBuscar.value.trim() : '');

    if (!np) {
        mostrarNotificacion('No hay ningún Número de Parte seleccionado.', 'error');
        return;
    }

    if (!prov) {
        mostrarNotificacion('Por favor seleccione o indique el Proveedor que desea eliminar.', 'error');
        if (provGeneral) provGeneral.focus();
        return;
    }

    const mensajeConfirm = `¿Está seguro de que desea eliminar únicamente al proveedor "${prov}" del Número de Parte "${np}"?\n\nSolo se descartará este proveedor de la tabla partprov (junto con su AQL y Skip Lot). El Número de Parte, su ECO y sus características se conservarán intactos.`;

    if (!confirm(mensajeConfirm)) {
        return;
    }

    fetch(`${API_BASE}eliminar-proveedor/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify({
            num_parte: np,
            proveedor: prov
        })
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            mostrarNotificacion(result.message || `El proveedor "${prov}" fue eliminado del N.P. "${np}".`, 'success');
            if (npBuscar) npBuscar.value = np;
            if (provBuscar) provBuscar.value = '';
            if (provGeneral) provGeneral.value = '';
            cargarProveedoresPorNP(np);
            cargarDatosNP(true);
        } else {
            mostrarNotificacion('Error al eliminar proveedor: ' + (result.error || 'No se pudo completar la operación'), 'error');
        }
    })
    .catch(error => {
        console.error('Error al eliminar proveedor:', error);
        mostrarNotificacion('Error al procesar la eliminación del proveedor: ' + error.message, 'error');
    });
}

/**
 * Elimina el Número de Parte activo en la base de datos tras confirmación
 */
function eliminarNP() {
    const np = document.getElementById('np_general').value.trim();

    if (!np) {
        mostrarNotificacion('No hay ningún Número de Parte seleccionado para eliminar.', 'error');
        return;
    }

    const mensajeConfirm = `¿Está seguro de que desea ELIMINAR COMPLETAMENTE el Número de Parte "${np}"?\n\nEsta acción eliminará el Número de Parte del catálogo, todos sus proveedores, reglas de AQL, ECO, Skip Lot y todas sus características de forma irreversible.`;

    if (!confirm(mensajeConfirm)) {
        return;
    }

    const payload = {
        num_parte: np
    };

    fetch(`${API_BASE}eliminar-np/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': obtenerCsrfToken()
        },
        body: JSON.stringify(payload)
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            mostrarNotificacion(`El Número de Parte "${np}" fue eliminado exitosamente.`, 'success');
            limpiarFormulario();
            cargarListaNPs();
        } else {
            mostrarNotificacion('Error al eliminar: ' + (result.error || 'No se pudo completar la operación'), 'error');
        }
    })
    .catch(error => {
        console.error('Error al eliminar NP:', error);
        mostrarNotificacion('Error al procesar la eliminación: ' + error.message, 'error');
    });
}

/**
 * Obtiene el token CSRF de las cookies o del input del formulario
 * @returns {string} CSRF Token
 */
function obtenerCsrfToken() {
    const csrfInput = document.querySelector('[name=csrfmiddlewaretoken]');
    if (csrfInput && csrfInput.value) {
        return csrfInput.value;
    }

    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, 10) === ('csrftoken=')) {
                cookieValue = decodeURIComponent(cookie.substring(10));
                break;
            }
        }
    }
    return cookieValue || '';
}

/**
 * Muestra notificaciones flotantes temporales (Toast)
 * @param {string} mensaje - Texto a mostrar
 * @param {string} tipo - 'success', 'error', 'info'
 */
function mostrarNotificacion(mensaje, tipo = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) {
        alert(mensaje);
        return;
    }

    const toast = document.createElement('div');
    toast.className = `toast ${tipo}`;
    toast.textContent = mensaje;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.transition = 'opacity 0.4s, transform 0.4s';
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 400);
    }, 4000);
}

/**
 * Escapa caracteres HTML para prevenir problemas de renderizado
 */
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

/**
 * 5. VISUALIZACIÓN DE DIBUJO TÉCNICO (PLANO PDF)
 * Replica exactamente el funcionamiento del módulo de inspección del auditor.
 */
function inicializarBotonDibujo() {
    const btnDibujo = document.getElementById('btn-dibujo');
    if (!btnDibujo) return;

    btnDibujo.addEventListener('click', function () {
        const urlBuscarInput = document.getElementById('url_buscar_dibujo');
        const urlBuscar = urlBuscarInput ? urlBuscarInput.value : '/listado-inspeccion/inspeccion/buscar-dibujo/';

        // Identificar el número de parte activo (desde dataset, campo general o buscador)
        const npGeneral = document.getElementById('np_general');
        const npBuscar = document.getElementById('buscar_num_parte');
        const numParte = (btnDibujo.dataset.numParte || '') ||
                         (npGeneral ? npGeneral.value.trim() : '') ||
                         (npBuscar ? npBuscar.value.trim() : '');

        if (!numParte) {
            mostrarNotificacion('Por favor ingrese o seleccione un Número de Parte primero.', 'error');
            if (npGeneral && !npGeneral.value.trim()) {
                npGeneral.focus();
            } else if (npBuscar && !npBuscar.value.trim()) {
                npBuscar.focus();
            }
            return;
        }

        const contenidoOriginal = btnDibujo.innerHTML;
        btnDibujo.disabled = true;
        btnDibujo.innerHTML = `
            <svg class="icono girando" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                <line x1="12" y1="2" x2="12" y2="6"></line>
                <line x1="12" y1="18" x2="12" y2="22"></line>
                <line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line>
                <line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line>
                <line x1="2" y1="12" x2="6" y2="12"></line>
                <line x1="18" y1="12" x2="22" y2="12"></line>
                <line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line>
                <line x1="16.24" y1="7.76" x2="19.07" y2="4.93"></line>
            </svg>
            Buscando...
        `;

        fetch(`${urlBuscar}?num_parte=${encodeURIComponent(numParte)}`)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`Error en el servidor: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.status === 'success' && data.url) {
                    mostrarNotificacion(`Abriendo plano de ${numParte}...`, 'success');
                    window.open(data.url, '_blank');
                } else {
                    mostrarNotificacion(data.message || 'No se pudo identificar el archivo de dibujo para esta pieza.', 'error');
                }
            })
            .catch(err => {
                console.error('Error al buscar el dibujo:', err);
                mostrarNotificacion('No se pudo identificar el archivo de dibujo para esta pieza.', 'error');
            })
            .finally(() => {
                btnDibujo.disabled = false;
                btnDibujo.innerHTML = contenidoOriginal;
            });
    });
}

// NOTA: La lógica de la Tarjeta 2 (Criterios AQL y Plan de Muestreo C=0)
// fue modularizada en su propio archivo: tabla_aql.js
