document.addEventListener('DOMContentLoaded', function() {
    const btnNuevoNP = document.getElementById('btn-nuevo-np');
    const btnEditarNP = document.getElementById('btn-editar-np');
    const numParteInput = document.getElementById('num_parte');
    const proveedorInput = document.getElementById('proveedor');
    const descripcionInput = document.getElementById('descripcion');
    const ecoInput = document.getElementById('eco');
    const aqlMedibleInput = document.getElementById('aql_medible');
    const aqlVisualInput = document.getElementById('aql_visual');
    const btnGuardar = document.querySelector('.cuerpo-formulario .btn-primario[style*="background-color: #008000;"]');

    let modo = 'nuevo'; // 'nuevo' o 'editar'

    // Elementos de autocompletado (DataLists)
    const dlNumParte = document.createElement('datalist');
    dlNumParte.id = 'dl_num_parte';
    document.body.appendChild(dlNumParte);
    numParteInput.setAttribute('list', 'dl_num_parte');

    const dlProveedor = document.createElement('datalist');
    dlProveedor.id = 'dl_proveedor';
    document.body.appendChild(dlProveedor);
    proveedorInput.setAttribute('list', 'dl_proveedor');

    function limpiarFormulario() {
        numParteInput.value = '';
        proveedorInput.value = '';
        descripcionInput.value = '';
        ecoInput.value = '';
        aqlMedibleInput.value = '';
        aqlVisualInput.value = '';
        document.querySelectorAll('.tabla-caracteristicas tbody').forEach(tbody => tbody.innerHTML = '');
        agregarFilaVacia(document.querySelector('.contenedor-tablas .tabla-seccion:nth-child(1) tbody'));
        agregarFilaVacia(document.querySelector('.contenedor-tablas .tabla-seccion:nth-child(2) tbody'));
    }

    btnNuevoNP.addEventListener('click', function() {
        if (modo !== 'nuevo' && !confirm('¿Desea cambiar a Nuevo NP? Los datos no guardados se perderán.')) return;
        modo = 'nuevo';
        limpiarFormulario();
        habilitarCampos(true);
        numParteInput.focus();
    });

    btnEditarNP.addEventListener('click', function() {
        modo = 'editar';
        limpiarFormulario();
        habilitarCampos(true); 
        // Deshabilitar excepto NumParte al inicio
        proveedorInput.disabled = true;
        descripcionInput.disabled = true;
        ecoInput.disabled = true;
        aqlMedibleInput.disabled = true;
        aqlVisualInput.disabled = true;
        
        cargarListaNPs();
        numParteInput.focus();
    });

    function habilitarCampos(habilitar) {
        numParteInput.disabled = !habilitar;
        proveedorInput.disabled = !habilitar;
        descripcionInput.disabled = !habilitar;
        ecoInput.disabled = !habilitar;
        aqlMedibleInput.disabled = !habilitar;
        aqlVisualInput.disabled = !habilitar;
    }

    function cargarListaNPs() {
        fetch('/modulo_principal/administrar-numeros-parte/api/nps/')
            .then(response => response.json())
            .then(data => {
                dlNumParte.innerHTML = '';
                if(data.nps) {
                    data.nps.forEach(np => {
                        const option = document.createElement('option');
                        option.value = np;
                        dlNumParte.appendChild(option);
                    });
                }
            });
    }

    numParteInput.addEventListener('change', function() {
        if (modo === 'editar' && this.value) {
            // Cargar proveedores para este NP
            fetch(`/modulo_principal/administrar-numeros-parte/api/proveedores/?np=${encodeURIComponent(this.value)}`)
                .then(response => response.json())
                .then(data => {
                    dlProveedor.innerHTML = '';
                    if(data.proveedores) {
                        data.proveedores.forEach(prov => {
                            const option = document.createElement('option');
                            option.value = prov;
                            dlProveedor.appendChild(option);
                        });
                    }
                    proveedorInput.disabled = false; // Habilitar proveedor
                    proveedorInput.focus();
                });
        }
    });

    proveedorInput.addEventListener('change', function() {
        if (modo === 'editar' && numParteInput.value && this.value) {
            // Cargar detalles
            fetch(`/modulo_principal/administrar-numeros-parte/api/detalles-np/?np=${encodeURIComponent(numParteInput.value)}&prov=${encodeURIComponent(this.value)}`)
                .then(response => response.json())
                .then(data => {
                    descripcionInput.value = data.descripcion || '';
                    ecoInput.value = data.eco || '';
                    aqlMedibleInput.value = data.aql_medible || '';
                    aqlVisualInput.value = data.aql_visual || '';
                    
                    // Habilitar todos
                    descripcionInput.disabled = false;
                    ecoInput.disabled = false;
                    aqlMedibleInput.disabled = false;
                    aqlVisualInput.disabled = false;

                    llenarTabla('.contenedor-tablas .tabla-seccion:nth-child(1) tbody', data.caracteristicas_prov);
                    llenarTabla('.contenedor-tablas .tabla-seccion:nth-child(2) tbody', data.caracteristicas_gen);
                });
        }
    });

    function llenarTabla(selector, datos) {
        const tbody = document.querySelector(selector);
        tbody.innerHTML = '';
        if (datos && datos.length > 0) {
            datos.forEach(item => {
                const tr = document.createElement('tr');
                tr.draggable = true;
                tr.innerHTML = `
                    <td><input type="text" value="${item.caracteristica || ''}"></td>
                    <td><input type="text" value="${item.medible || ''}"></td>
                    <td><input type="text" value="${item.visual || ''}"></td>
                `;
                tbody.appendChild(tr);
                configurarFilaDragDrop(tr);
                configurarFilaInput(tr);
            });
        }
        agregarFilaVacia(tbody);
    }

    function agregarFilaVacia(tbody) {
        const tr = document.createElement('tr');
        tr.draggable = true;
        tr.innerHTML = `
            <td><input type="text" placeholder="Nueva caract"></td>
            <td><input type="text"></td>
            <td><input type="text"></td>
        `;
        tbody.appendChild(tr);
        configurarFilaDragDrop(tr);
        configurarFilaInput(tr);
    }

    function configurarFilaInput(tr) {
        const inputs = tr.querySelectorAll('input');
        inputs.forEach(input => {
            input.addEventListener('input', function() {
                const tbody = tr.parentElement;
                const lastRow = tbody.lastElementChild;
                const isLastRow = tr === lastRow;
                
                let hasValue = Array.from(inputs).some(inp => inp.value.trim() !== '');
                
                if (isLastRow && hasValue) {
                    agregarFilaVacia(tbody);
                }
            });
        });
    }

    // --- Lógica Drag & Drop ---
    let draggedRow = null;

    function configurarFilaDragDrop(tr) {
        tr.addEventListener('dragstart', function(e) {
            draggedRow = tr;
            e.dataTransfer.effectAllowed = 'move';
            tr.style.opacity = '0.5';
        });
        tr.addEventListener('dragend', function() {
            draggedRow = null;
            tr.style.opacity = '1';
        });
    }

    document.querySelectorAll('.tabla-caracteristicas tbody').forEach(tbody => {
        tbody.addEventListener('dragover', function(e) {
            e.preventDefault();
            e.dataTransfer.dropEffect = 'move';
            return false;
        });
        tbody.addEventListener('dragenter', function(e) {
            e.preventDefault();
        });
        tbody.addEventListener('drop', function(e) {
            e.preventDefault();
            if (draggedRow && draggedRow.parentElement !== tbody) {
                // Mover fila (clonarla y agregarla)
                const trCopy = draggedRow.cloneNode(true);
                configurarFilaDragDrop(trCopy);
                configurarFilaInput(trCopy);
                // Insertarla antes de la última fila vacía
                tbody.insertBefore(trCopy, tbody.lastElementChild);
            }
            return false;
        });
    });

    // Inicializar tablas
    document.querySelectorAll('.tabla-caracteristicas tbody').forEach(tbody => {
        tbody.innerHTML = '';
        agregarFilaVacia(tbody);
    });
    habilitarCampos(false); // Iniciar bloqueado hasta elegir modo

    // Guardar
    btnGuardar.addEventListener('click', function() {
        const payload = {
            modo: modo,
            num_parte: numParteInput.value,
            proveedor: proveedorInput.value,
            descripcion: descripcionInput.value,
            eco: ecoInput.value,
            aql_medible: aqlMedibleInput.value,
            aql_visual: aqlVisualInput.value,
            caracteristicas_prov: obtenerDatosTabla('.contenedor-tablas .tabla-seccion:nth-child(1) tbody'),
            caracteristicas_gen: obtenerDatosTabla('.contenedor-tablas .tabla-seccion:nth-child(2) tbody')
        };

        if(!payload.num_parte) {
            alert('Ingrese el Número de Parte');
            return;
        }

        fetch('/modulo_principal/administrar-numeros-parte/api/guardar-np/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : getCookie('csrftoken')
            },
            body: JSON.stringify(payload)
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert('Guardado exitosamente');
                if(confirm('¿Desea hacer otra operación?')) {
                    window.location.reload();
                }
            } else {
                alert('Error al guardar: ' + data.error);
            }
        });
    });

    function obtenerDatosTabla(selector) {
        const datos = [];
        document.querySelectorAll(`${selector} tr`).forEach(tr => {
            const inputs = tr.querySelectorAll('input');
            if (inputs[0].value.trim() !== '') {
                datos.push({
                    caracteristica: inputs[0].value.trim(),
                    medible: inputs[1].value.trim(),
                    visual: inputs[2].value.trim()
                });
            }
        });
        return datos;
    }

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
});
