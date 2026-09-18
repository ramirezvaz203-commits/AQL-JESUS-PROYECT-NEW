document.addEventListener('DOMContentLoaded', function() {
    const inputLote = document.getElementById('no_lote');
    const selectUom = document.getElementById('tipo_uom');
    const btnIniciar = document.getElementById('btn-iniciar-verificacion');
    const listaCaracteristicas = document.getElementById('lista-caracteristicas');
    
    const panelMedicion = document.getElementById('panel-medicion');
    const lblNombreCarac = document.getElementById('lbl-nombre-carac');
    const contadorActual = document.getElementById('contador-actual');
    const contadorTotal = document.getElementById('contador-total');
    const inputMinimo = document.getElementById('val_minimo');
    const inputMaximo = document.getElementById('val_maximo');
    const inputLectura = document.getElementById('input_lectura');
    const btnContinuar = document.getElementById('btn-continuar-medicion');
    const spanMalosMedibles = document.getElementById('malos-medibles');

    let caracteristicaSeleccionada = null;
    let muestraRequerida = 0;
    let indiceActualMuestra = 0;
    let malosMediblesCount = 0;

    // 1. Candado de seguridad para habilitar el botón "Iniciar Verificación"
    function validarFormularioInicio() {
        const loteLleno = inputLote.value.trim() !== '';
        const uomSeleccionado = selectUom.value !== '';
        const caracSeleccionada = caracteristicaSeleccionada !== null;

        if (loteLleno && uomSeleccionado && caracSeleccionada) {
            btnIniciar.disabled = false;
        } else {
            btnIniciar.disabled = true;
        }
    }

    inputLote.addEventListener('input', validarFormularioInicio);
    selectUom.addEventListener('change', validarFormularioInicio);

    // 2. Selección de característica en la lista derecha
    if (listaCaracteristicas) {
        listaCaracteristicas.addEventListener('click', function(event) {
            const item = event.target.closest('.item-caracteristica');
            if (item) {
                document.querySelectorAll('.item-caracteristica').forEach(el => {
                    el.classList.remove('seleccionado');
                });
                item.classList.add('seleccionado');
                
                caracteristicaSeleccionada = {
                    id: item.getAttribute('data-id'),
                    nombre: item.getAttribute('data-nombre'),
                    min: parseFloat(item.getAttribute('data-min')) || 0,
                    max: parseFloat(item.getAttribute('data-max')) || 0,
                    categoria: item.getAttribute('data-categoria')
                };
                
                validarFormularioInicio();
            }
        });
    }

    // 3. Al hacer clic en "Iniciar Verificación"
    btnIniciar.addEventListener('click', function() {
        if (!caracteristicaSeleccionada) return;

        // Ocultar o bloquear la lista mientras se mide
        panelMedicion.classList.remove('oculto');
        
        // Cargar datos en el panel lateral derecho
        lblNombreCarac.textContent = caracteristicaSeleccionada.nombre;
        inputMinimo.value = caracteristicaSeleccionada.min;
        inputMaximo.value = caracteristicaSeleccionada.max;
        
        // Obtener tamaño de muestra medible calculada previamente en el HTML
        muestraRequerida = parseInt(document.getElementById('muestra_medible_val').value) || 1;
        contadorTotal.textContent = muestraRequerida;
        
        indiceActualMuestra = 0;
        contadorActual.value = 0;
        contadorActual.textContent = indiceActualMuestra;
        
        inputLectura.value = '';
        inputLectura.focus();
    });

    // 4. Ciclo de captura de cada pieza (Botón Continuar)
    btnContinuar.addEventListener('click', function() {
        const lecturaReal = parseFloat(inputLectura.value);

        if (isNaN(lecturaReal)) {
            alert("Por favor, ingrese un valor numérico válido para la lectura.");
            return;
        }

        const min = caracteristicaSeleccionada.min;
        const max = caracteristicaSeleccionada.max;

        // Validación de tolerancia: Menor al mínimo o mayor al máximo se considera NO CONFORME (Malo)
        let esConforme = true;
        if (min > 0 && lecturaReal < min) esConforme = false;
        if (max > 0 && lecturaReal > max) esConforme = false;

        if (!esConforme) {
            malosMediblesCount++;
            spanMalosMedibles.textContent = malosMediblesCount;
            alert("¡Característica rechazada! El valor está fuera de tolerancia.");
        } else {
            alert("Característica aceptada.");
        }

        // Avanzar contador de muestras
        indiceActualMuestra++;
        contadorActual.textContent = indiceActualMuestra;
        inputLectura.value = '';
        inputLectura.focus();

        // Al completar el total de muestras requeridas por el AQL
        if (indiceActualMuestra >= muestraRequerida) {
            alert("Se ha completado la verificación de la muestra para esta característica.");
            panelMedicion.classList.add('oculto');
            btnIniciar.disabled = true;
            caracteristicaSeleccionada = null;
            document.querySelectorAll('.item-caracteristica').forEach(el => el.classList.remove('seleccionado'));
        }
    });
});