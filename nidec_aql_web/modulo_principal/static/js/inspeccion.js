document.addEventListener('DOMContentLoaded', function() {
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

    if(inputLote) inputLote.addEventListener('input', validarCandado);
    if(selectUom) selectUom.addEventListener('change', validarCandado);

    // --- PASO 2: SELECCIONAR CARACTERÍSTICA DE LA LISTA ---
    if (listaCaracteristicas) {
        listaCaracteristicas.addEventListener('click', function(e) {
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
                    categoria: item.dataset.categoria
                };
                validarCandado();
            }
        });
    }

    // --- PASO 3: INICIAR VERIFICACIÓN (CARGAR EL IFRAME CORRECTO) ---
if (btnIniciar) {
        btnIniciar.addEventListener('click', function() {
            // Ocultamos la lista para dar espacio al Iframe
            if(contenedorLista) contenedorLista.classList.add('oculto');

            const idPrincipal = hiddenIdPrincipal ? hiddenIdPrincipal.value : '';
            
            // NUEVO: Leemos las rutas exactas calculadas por Django desde el HTML
            const urlBaseMedicion = document.getElementById('url_medicion').value;
            const urlBaseVisual = document.getElementById('url_visual').value;

            // EVALUACIÓN: ¿ES MEDIBLE O VISUAL?
            if (caractSeleccionada.categoria === 'MEDIBLE') {
                const muestra = document.getElementById('muestra_medible_val').value || 1;
                
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&min=${caractSeleccionada.min}&max=${caractSeleccionada.max}&muestra=${muestra}`;
                
                // Concatenamos la ruta dinámica con los parámetros
                iframeMedicion.src = urlBaseMedicion + params;
                iframeMedicion.classList.remove('oculto');

            } else {
                const muestra = document.getElementById('muestra_visual_val') ? document.getElementById('muestra_visual_val').value : 1;
                
                const params = `?id_caract=${caractSeleccionada.id}&id_principal=${idPrincipal}&nombre=${encodeURIComponent(caractSeleccionada.nombre)}&muestra=${muestra}`;
                
                // Concatenamos la ruta dinámica con los parámetros
                iframeVisual.src = urlBaseVisual + params;
                iframeVisual.classList.remove('oculto');
            }
        });
    }

    // --- PASO 4: FUNCIONES GLOBALES PARA COMUNICARSE CON LOS IFRAMES ---
    
    // Esta función la ejecutará el Iframe cuando una pieza salga defectuosa
    window.actualizarContadores = function(malosMedibles, malosVisuales) {
        if (spanMedibles) spanMedibles.textContent = malosMedibles;
        if (spanVisuales) spanVisuales.textContent = malosVisuales;
    };

    // Esta función la ejecutará el Iframe cuando termine de medir toda la muestra
    window.cerrarPanel = function() {
        iframeMedicion.classList.add('oculto');
        iframeVisual.classList.add('oculto');
        iframeMedicion.src = 'about:blank';
        iframeVisual.src = 'about:blank';

        if(contenedorLista) contenedorLista.classList.remove('oculto');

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
            if(data.status === 'success') {
                // Llenar datos de la ventana modal
                document.getElementById('rep-lote').textContent = inputLote;
                document.getElementById('rep-ppm-med').value = data.malos_medibles;
                document.getElementById('rep-ppm-vis').value = data.malos_visuales;
                document.getElementById('rep-totales').value = data.total_defectos;

                const cartel = document.getElementById('cartel-veredicto');
                const texto = document.getElementById('texto-veredicto');
                const camposRechazo = document.getElementById('campos-rechazo');
                const btnFinal = document.getElementById('btn-accion-final');

                // Aplicar estilos según dictamen
                if (data.veredicto === 'RECHAZADO') {
                    cartel.className = 'cartel-estado cartel-rechazado';
                    texto.textContent = 'LOTE RECHAZADO';
                    camposRechazo.classList.remove('oculto');
                    btnFinal.textContent = 'Guardar y Generar SCAR';
                } else {
                    cartel.className = 'cartel-estado cartel-aceptado';
                    texto.textContent = 'LOTE ACEPTADO';
                    camposRechazo.classList.add('oculto');
                    btnFinal.textContent = 'Imprimir Etiqueta de Liberación';
                } 

                // Desplegar la ventana flotante
                document.getElementById('modal-veredicto').classList.remove('oculto');
            }
        });
    }

    // Botón para concluir el proceso definitivamente y salir
    const btnAccionFinal = document.getElementById('btn-accion-final');
    if (btnAccionFinal) {
        btnAccionFinal.addEventListener('click', function() {
            alert('En la siguiente fase programaremos el UPDATE a la Base de Datos para limpiar el lote de la memoria.');
            window.location.href = "{% url 'modulo_principal:prioridades' %}"; // Regresa al Módulo 2
        });
    }
});