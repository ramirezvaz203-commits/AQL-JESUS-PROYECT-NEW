/**
 * ==========================================================================
 * COMPONENTE: TABLA DE MUESTREO C=0 Y CRITERIOS AQL INTERACTIVOS
 * Vanilla JavaScript
 * Nidec AQL Web - Módulo Principal
 * ==========================================================================
 */

let objetivoAqlActivo = 'medible'; // 'medible' o 'visual'

document.addEventListener('DOMContentLoaded', function () {
    // Inicializar tabla si existe en la página
    if (document.getElementById('tabla-aql-matriz')) {
        inicializarTablaAql();
    }
});

/**
 * Inicializa los eventos de la tabla interactiva de muestreo C=0
 */
function inicializarTablaAql() {
    const tabla = document.getElementById('tabla-aql-matriz');
    if (!tabla || tabla.dataset.aqlInicializado === 'true') return;
    tabla.dataset.aqlInicializado = 'true';

    // Listeners para las cabeceras de columnas (th.th-aql)
    const encabezados = tabla.querySelectorAll('th.th-aql');
    encabezados.forEach(th => {
        const valorAql = th.getAttribute('data-col-aql');
        if (!valorAql) return;

        th.addEventListener('click', function () {
            asignarAqlDesdeColumna(valorAql);
        });

        // Efecto hover sobre columna completa
        th.addEventListener('mouseenter', function () {
            resaltarHoverColumna(valorAql, true);
        });
        th.addEventListener('mouseleave', function () {
            resaltarHoverColumna(valorAql, false);
        });
    });

    // Listeners para las celdas de datos (td.celda-aql)
    const celdas = tabla.querySelectorAll('td.celda-aql');
    celdas.forEach(td => {
        const valorAql = td.getAttribute('data-aql');
        if (!valorAql) return;

        td.addEventListener('click', function () {
            asignarAqlDesdeColumna(valorAql);
        });

        // Efecto hover sobre columna completa
        td.addEventListener('mouseenter', function () {
            resaltarHoverColumna(valorAql, true);
        });
        td.addEventListener('mouseleave', function () {
            resaltarHoverColumna(valorAql, false);
        });
    });

    // Estado inicial de objetivo activo
    fijarObjetivoAql('medible');
    actualizarResaltadoAql();
}

/**
 * Fija el objetivo al cual se le asignará el AQL al hacer clic en la tabla ('medible' o 'visual')
 * @param {'medible'|'visual'} tipo
 */
function fijarObjetivoAql(tipo) {
    objetivoAqlActivo = tipo;

    const cajaMedible = document.getElementById('caja-aql-medible');
    const cajaVisual = document.getElementById('caja-aql-visual');
    const pillMedible = document.getElementById('pill-activo-medible');
    const pillVisual = document.getElementById('pill-activo-visual');
    const textoTip = document.getElementById('texto-tip-aql');

    if (tipo === 'medible') {
        if (cajaMedible) cajaMedible.classList.add('objetivo-activo');
        if (cajaVisual) cajaVisual.classList.remove('objetivo-activo');
        if (pillMedible) pillMedible.style.display = 'inline-block';
        if (pillVisual) pillVisual.style.display = 'none';
        if (textoTip) {
            textoTip.innerHTML = 'Asignando a: <strong style="color: #1d4ed8;">MEDIBLE</strong>. Clic en VISUAL para cambiar.';
        }
    } else {
        if (cajaVisual) cajaVisual.classList.add('objetivo-activo');
        if (cajaMedible) cajaMedible.classList.remove('objetivo-activo');
        if (pillVisual) pillVisual.style.display = 'inline-block';
        if (pillMedible) pillMedible.style.display = 'none';
        if (textoTip) {
            textoTip.innerHTML = 'Asignando a: <strong style="color: #7e22ce;">VISUAL</strong>. Clic en MEDIBLE para cambiar.';
        }
    }
}

/**
 * Asigna un valor de AQL seleccionado EXCLUSIVAMENTE a la categoría activa actual
 * @param {string} valorAql - Valor en formato '0.010', '0.400', etc.
 */
function asignarAqlDesdeColumna(valorAql) {
    if (!valorAql) return;

    // Normalizar valor a 3 decimales
    const num = parseFloat(valorAql);
    if (isNaN(num)) return;
    const valorFormateado = num.toFixed(3);

    const selectMedible = document.getElementById('aql_medible');
    const selectVisual = document.getElementById('aql_visual');

    if (objetivoAqlActivo === 'medible') {
        if (selectMedible) {
            selectMedible.value = valorFormateado;
            if (typeof mostrarNotificacion === 'function') {
                mostrarNotificacion(`AQL Medible asignado a ${valorFormateado}`, 'info');
            }
        }
    } else if (objetivoAqlActivo === 'visual') {
        if (selectVisual) {
            selectVisual.value = valorFormateado;
            if (typeof mostrarNotificacion === 'function') {
                mostrarNotificacion(`AQL Visual asignado a ${valorFormateado}`, 'info');
            }
        }
    }

    actualizarResaltadoAql();
}

/**
 * Actualiza las etiquetas numéricas de las cajas laterales y resalta las columnas en la tabla
 */
function actualizarResaltadoAql() {
    const selectMedible = document.getElementById('aql_medible');
    const selectVisual = document.getElementById('aql_visual');
    const badgeMedible = document.getElementById('badge-valor-medible');
    const badgeVisual = document.getElementById('badge-valor-visual');

    const valMedible = selectMedible && selectMedible.value ? parseFloat(selectMedible.value).toFixed(3) : '';
    const valVisual = selectVisual && selectVisual.value ? parseFloat(selectVisual.value).toFixed(3) : '';

    // Actualizar cajas laterales de visualización
    if (badgeMedible) {
        badgeMedible.textContent = valMedible || '---';
    }
    if (badgeVisual) {
        badgeVisual.textContent = valVisual || '---';
    }

    const tabla = document.getElementById('tabla-aql-matriz');
    if (!tabla) return;

    // Limpiar todas las clases de resaltado previas
    const clasesLimpiar = [
        'col-medible-th', 'col-medible-td',
        'col-visual-th', 'col-visual-td',
        'col-ambos-th', 'col-ambos-td'
    ];

    tabla.querySelectorAll('th, td').forEach(el => {
        clasesLimpiar.forEach(cls => el.classList.remove(cls));
    });

    // Caso 1: Ambos criterios tienen el mismo valor AQL
    if (valMedible && valVisual && valMedible === valVisual) {
        const thCoincidente = tabla.querySelector(`th[data-col-aql="${valMedible}"]`);
        if (thCoincidente) thCoincidente.classList.add('col-ambos-th');

        const celdasCoincidentes = tabla.querySelectorAll(`td[data-aql="${valMedible}"]`);
        celdasCoincidentes.forEach(td => td.classList.add('col-ambos-td'));
        return;
    }

    // Caso 2: Criterios diferentes o individuales
    if (valMedible) {
        const thMed = tabla.querySelector(`th[data-col-aql="${valMedible}"]`);
        if (thMed) thMed.classList.add('col-medible-th');

        const celdasMed = tabla.querySelectorAll(`td[data-aql="${valMedible}"]`);
        celdasMed.forEach(td => td.classList.add('col-medible-td'));
    }

    if (valVisual) {
        const thVis = tabla.querySelector(`th[data-col-aql="${valVisual}"]`);
        if (thVis) thVis.classList.add('col-visual-th');

        const celdasVis = tabla.querySelectorAll(`td[data-aql="${valVisual}"]`);
        celdasVis.forEach(td => td.classList.add('col-visual-td'));
    }
}

/**
 * Resalta visualmente una columna completa al pasar el cursor (hover)
 * @param {string} valorAql - Valor AQL de la columna
 * @param {boolean} activar - true para resaltar, false para remover
 */
function resaltarHoverColumna(valorAql, activar) {
    const tabla = document.getElementById('tabla-aql-matriz');
    if (!tabla || !valorAql) return;

    const num = parseFloat(valorAql);
    if (isNaN(num)) return;
    const aqlStr = num.toFixed(3);

    const th = tabla.querySelector(`th[data-col-aql="${aqlStr}"]`);
    const celdas = tabla.querySelectorAll(`td[data-aql="${aqlStr}"]`);

    if (activar) {
        if (th) th.classList.add('col-hover-th');
        celdas.forEach(td => td.classList.add('col-hover-td'));
    } else {
        if (th) th.classList.remove('col-hover-th');
        celdas.forEach(td => td.classList.remove('col-hover-td'));
    }
}

/**
 * Alterna la visibilidad de la tabla interactiva de muestreo C=0
 */
function toggleTablaAql() {
    const contenedor = document.getElementById('contenedor-tabla-aql');
    const textoBtn = document.getElementById('texto-btn-toggle-aql');
    const cardCompleta = document.querySelector('.card-aql-completa');
    if (!contenedor) return;

    const estaOculta = contenedor.classList.contains('oculto');

    if (estaOculta) {
        contenedor.classList.remove('oculto');
        if (cardCompleta) cardCompleta.classList.remove('tabla-colapsada');
        if (textoBtn) textoBtn.textContent = 'Ocultar Tabla';
    } else {
        contenedor.classList.add('oculto');
        if (cardCompleta) cardCompleta.classList.add('tabla-colapsada');
        if (textoBtn) textoBtn.textContent = 'Mostrar Tabla';
    }
}

