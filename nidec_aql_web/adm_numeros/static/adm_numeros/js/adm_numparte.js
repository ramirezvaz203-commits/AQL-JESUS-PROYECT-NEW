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
    inicializarCasillasCalidad();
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

            // Sincronizar casilla Skip Lot y Alerta de Calidad
            const chkSkipLot = document.getElementById('skip_lot_habilitado');
            if (chkSkipLot) {
                chkSkipLot.checked = Boolean(data.skip_lot_habilitado);
            }
            const chkAlerta = document.getElementById('alerta_calidad');
            if (chkAlerta) {
                chkAlerta.checked = Boolean(data.alerta_calidad);
            }
            actualizarEstilosCasillas();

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

    const chkSkipLot = document.getElementById('skip_lot_habilitado');
    const skipLotHabilitado = chkSkipLot ? chkSkipLot.checked : false;

    const chkAlerta = document.getElementById('alerta_calidad');
    const alertaCalidad = chkAlerta ? chkAlerta.checked : false;

    // Recolectar lista dinámica de características
    const caracteristicasArray = recolectarDatosTablaCaracteristicas();

    const payload = {
        num_parte: numParte,
        proveedor: proveedor,
        descripcion: descripcion,
        eco: ecoVal !== '' ? parseInt(ecoVal, 10) : null,
        aql_medible: aqlMedible !== '' ? parseFloat(aqlMedible) : null,
        aql_visual: aqlVisual !== '' ? parseFloat(aqlVisual) : null,
        skip_lot_habilitado: skipLotHabilitado,
        alerta_calidad: alertaCalidad,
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
 * 3. GESTIÓN DINÁMICA DE LA TABLA Y CAPTURA MODULAR DE CARACTERÍSTICAS
 */

/**
 * Cambia la vista de características entre la tabla completa y los paneles de captura
 * (Nominal, Max Min, Visual) inspirados en la interfaz legacy.
 * OJO: La tabla no se elimina del DOM, solo se alterna su visibilidad.
 * @param {string} modo - 'NOMINAL', 'MAX_MIN', 'VISUAL' o 'TABLA'
 */
function cambiarModoCaptura(modo) {
    const panelCaptura = document.getElementById('panel-captura-caracteristica');
    const contenedorTabla = document.getElementById('contenedor-tabla-caracteristicas');
    const vistaNominal = document.getElementById('vista-nominal');
    const vistaMaxmin = document.getElementById('vista-maxmin');
    const vistaVisual = document.getElementById('vista-visual');

    const btnNominal = document.getElementById('btn-modo-nominal');
    const btnMaxmin = document.getElementById('btn-modo-maxmin');
    const btnVisual = document.getElementById('btn-modo-visual');
    const btnTabla = document.getElementById('btn-modo-tabla');

    // Desactivar clase activa en todos los botones superiores
    [btnNominal, btnMaxmin, btnVisual, btnTabla].forEach(btn => {
        if (btn) btn.classList.remove('activo');
    });

    if (modo === 'TABLA') {
        if (panelCaptura) panelCaptura.style.display = 'none';
        if (contenedorTabla) contenedorTabla.style.display = 'block';
        if (btnTabla) btnTabla.classList.add('activo');
        return;
    }

    // Mostrar panel de captura y ocultar la tabla
    if (panelCaptura) panelCaptura.style.display = 'block';
    if (contenedorTabla) contenedorTabla.style.display = 'none';

    // Ocultar todas las subvistas para mostrar solo la solicitada
    if (vistaNominal) vistaNominal.style.display = 'none';
    if (vistaMaxmin) vistaMaxmin.style.display = 'none';
    if (vistaVisual) vistaVisual.style.display = 'none';

    if (modo === 'NOMINAL') {
        if (vistaNominal) vistaNominal.style.display = 'block';
        if (btnNominal) btnNominal.classList.add('activo');
        const inp = document.getElementById('inp-nom-valor');
        if (inp) inp.focus();
    } else if (modo === 'MAX_MIN') {
        if (vistaMaxmin) vistaMaxmin.style.display = 'block';
        if (btnMaxmin) btnMaxmin.classList.add('activo');
        const inp = document.getElementById('inp-mm-min');
        if (inp) inp.focus();
    } else if (modo === 'VISUAL') {
        if (vistaVisual) vistaVisual.style.display = 'block';
        if (btnVisual) btnVisual.classList.add('activo');
        const inp = document.getElementById('inp-vis-desc');
        if (inp) inp.focus();
    }
}

/**
 * Procesa la captura de características según su tipología (Nominal, Max-Min o Visual),
 * calcula las tolerancias y cotas nominales correspondientes,
 * y las persiste tanto en el backend como en la tabla interactiva.
 * @param {string} tipo - 'NOMINAL', 'MAX_MIN' o 'VISUAL'
 */
function agregarCaracteristicaCapturada(tipo) {
    const npInput = document.getElementById('np_general');
    const npBuscar = document.getElementById('buscar_num_parte');
    const numParte = (npInput && npInput.value.trim()) ? npInput.value.trim() : (npBuscar ? npBuscar.value.trim() : '');

    if (!numParte) {
        mostrarNotificacion('Por favor ingrese o seleccione un Número de Parte en la sección General antes de registrar características.', 'error');
        if (npInput) npInput.focus();
        return;
    }

    let payload = {
        num_parte: numParte,
        tipo: tipo
    };

    if (tipo === 'NOMINAL') {
        const inpValor = document.getElementById('inp-nom-valor');
        const inpMas = document.getElementById('inp-nom-mas');
        const inpMenos = document.getElementById('inp-nom-menos');
        const inpMetodo = document.getElementById('inp-nom-metodo');

        const valor = inpValor ? inpValor.value.trim() : '';
        const mas = inpMas ? inpMas.value.trim() : '';
        const menos = inpMenos ? inpMenos.value.trim() : '';
        const metodo = inpMetodo ? inpMetodo.value.trim().toUpperCase() : '';

        if (!valor) {
            mostrarNotificacion('Debe ingresar el valor nominal exacto.', 'error');
            if (inpValor) inpValor.focus();
            return;
        }

        payload.nominal = valor;
        payload.tolerancia_mas = mas !== '' ? parseFloat(mas) : 0.0;
        payload.tolerancia_menos = menos !== '' ? parseFloat(menos) : 0.0;
        payload.met_inspeccion = metodo;

    } else if (tipo === 'MAX_MIN') {
        const inpMin = document.getElementById('inp-mm-min');
        const inpMax = document.getElementById('inp-mm-max');
        const inpMetodo = document.getElementById('inp-mm-metodo');

        const minStr = inpMin ? inpMin.value.trim() : '';
        const maxStr = inpMax ? inpMax.value.trim() : '';
        const metodo = inpMetodo ? inpMetodo.value.trim().toUpperCase() : '';

        if (minStr === '' || maxStr === '') {
            mostrarNotificacion('Debe ingresar tanto el valor inferior (mínimo) como el superior (máximo).', 'error');
            if (minStr === '' && inpMin) inpMin.focus();
            else if (inpMax) inpMax.focus();
            return;
        }

        const minVal = parseFloat(minStr);
        const maxVal = parseFloat(maxStr);

        if (isNaN(minVal) || isNaN(maxVal)) {
            mostrarNotificacion('Los límites inferior y superior deben ser números válidos.', 'error');
            return;
        }

        if (minVal > maxVal) {
            mostrarNotificacion('El límite inferior no puede ser mayor al límite superior.', 'error');
            if (inpMin) inpMin.focus();
            return;
        }

        // Definición de rango/intervalo directo:
        // El valor inferior ingresado se guarda en la columna 'caracteristica',
        // el valor superior en la columna 'mas', y la columna 'menos' queda vacía.
        payload.min_val = minVal;
        payload.max_val = maxVal;
        payload.caracteristica = minStr;
        payload.mas = maxVal;
        payload.menos = '';
        payload.met_inspeccion = metodo;
        payload.categoria = 'MEDIBLE';

    } else if (tipo === 'VISUAL') {
        const inpDesc = document.getElementById('inp-vis-desc');
        const inpMetodo = document.getElementById('inp-vis-metodo');

        const desc = inpDesc ? inpDesc.value.trim() : '';
        const metodo = inpMetodo ? inpMetodo.value.trim().toUpperCase() : 'VISUAL';

        if (!desc) {
            mostrarNotificacion('Debe ingresar la descripción de la característica visual.', 'error');
            if (inpDesc) inpDesc.focus();
            return;
        }

        payload.caracteristica = desc;
        payload.met_inspeccion = metodo || 'VISUAL';
    }

    // Petición AJAX POST al backend Django
    fetch(`${API_BASE}agregar-caracteristica/`, {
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
        if (result.success && result.caracteristica) {
            // Insertar la característica guardada en la tabla
            agregarFilaCaracteristica(result.caracteristica);

            mostrarNotificacion(`Característica "${result.caracteristica.caracteristica}" guardada con éxito.`, 'success');

            // Limpiar inputs del formulario actual para facilitar capturas consecutivas
            limpiarInputsSubvista(tipo);
        } else {
            mostrarNotificacion('Error al guardar: ' + (result.error || 'Respuesta no válida'), 'error');
        }
    })
    .catch(error => {
        console.error('Error al agregar característica:', error);
        mostrarNotificacion('No se pudo guardar la característica: ' + error.message, 'error');
    });
}

/**
 * Limpia los campos de entrada de la subvista correspondiente
 * @param {string} tipo - 'NOMINAL', 'MAX_MIN' o 'VISUAL'
 */
function limpiarInputsSubvista(tipo) {
    if (tipo === 'NOMINAL') {
        const v = document.getElementById('inp-nom-valor');
        const mas = document.getElementById('inp-nom-mas');
        const menos = document.getElementById('inp-nom-menos');
        if (v) { v.value = ''; v.focus(); }
        if (mas) mas.value = '';
        if (menos) menos.value = '';
    } else if (tipo === 'MAX_MIN') {
        const min = document.getElementById('inp-mm-min');
        const max = document.getElementById('inp-mm-max');
        if (min) { min.value = ''; min.focus(); }
        if (max) max.value = '';
    } else if (tipo === 'VISUAL') {
        const desc = document.getElementById('inp-vis-desc');
        if (desc) { desc.value = ''; desc.focus(); }
    }
}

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
function toggleSkipLotCampos() {}
function actualizarMetasUI() {}
function actualizarBadgeEstadoUI() {}

/**
 * Inicializa listeners en las casillas interactivas de Skip Lot y Alerta de Calidad
 */
function inicializarCasillasCalidad() {
    ['skip_lot_habilitado', 'alerta_calidad'].forEach(id => {
        const input = document.getElementById(id);
        if (!input) return;
        input.addEventListener('change', actualizarEstilosCasillas);
    });
    actualizarEstilosCasillas();
}

/**
 * Sincroniza la clase activa en las tarjetas de casillas según su estado checked
 */
function actualizarEstilosCasillas() {
    ['skip_lot_habilitado', 'alerta_calidad'].forEach(id => {
        const input = document.getElementById(id);
        if (!input) return;
        const card = input.closest('.casilla-card');
        if (card) {
            card.classList.toggle('activa', Boolean(input.checked));
        }
    });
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

    // Limpiar inputs de captura modular y restablecer vista a la tabla
    limpiarInputsSubvista('NOMINAL');
    limpiarInputsSubvista('MAX_MIN');
    limpiarInputsSubvista('VISUAL');
    cambiarModoCaptura('TABLA');

    // Restablecer Skip Lot y Alerta
    toggleSkipLotCampos();
    const chkSkipLot = document.getElementById('skip_lot_habilitado');
    if (chkSkipLot) chkSkipLot.checked = false;
    const chkAlerta = document.getElementById('alerta_calidad');
    if (chkAlerta) chkAlerta.checked = false;
    actualizarEstilosCasillas();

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
