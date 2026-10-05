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
        document.querySelector('#tabla-caract-prov tbody').innerHTML = '';
        document.querySelector('#tabla-caract-gen tbody').innerHTML = '';
        agregarFilaVacia('#tabla-caract-prov');
        agregarFilaVacia('#tabla-caract-gen');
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
        if (this.value) {
            fetch(`/modulo_principal/administrar-numeros-parte/api/detalles-np/?np=${encodeURIComponent(this.value)}&prov=`)
                .then(response => response.json())
                .then(data => {
                    descripcionInput.value = data.descripcion || '';
                    ecoInput.value = data.eco || '';
                    descripcionInput.disabled = false;
                    ecoInput.disabled = false;
                    
                    llenarTabla('#tabla-caract-prov', data.caracteristicas_prov);
                    llenarTabla('#tabla-caract-gen', data.caracteristicas_gen);
                });

            if (modo === 'editar') {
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
                        proveedorInput.disabled = false;
                        proveedorInput.focus();
                    });
            }
        }
    });

    proveedorInput.addEventListener('change', function() {
        if (modo === 'editar' && numParteInput.value && this.value) {
            fetch(`/modulo_principal/administrar-numeros-parte/api/detalles-np/?np=${encodeURIComponent(numParteInput.value)}&prov=${encodeURIComponent(this.value)}`)
                .then(response => response.json())
                .then(data => {
                    descripcionInput.value = data.descripcion || '';
                    ecoInput.value = data.eco || '';
                    aqlMedibleInput.value = data.aql_medible || '';
                    aqlVisualInput.value = data.aql_visual || '';
                    
                    descripcionInput.disabled = false;
                    ecoInput.disabled = false;
                    aqlMedibleInput.disabled = false;
                    aqlVisualInput.disabled = false;

                    llenarTabla('#tabla-caract-prov', data.caracteristicas_prov);
                    llenarTabla('#tabla-caract-gen', data.caracteristicas_gen);
                });
        }
    });

    function crearFilaHTML(tablaId, item = {}) {
        return `
            <td><input type="text" value="${item.caracteristica || ''}" placeholder="Característica"></td>
            <td><input type="text" value="${item.mas !== null && item.mas !== undefined ? item.mas : ''}" style="width: 50px;"></td>
            <td><input type="text" value="${item.menos !== null && item.menos !== undefined ? item.menos : ''}" style="width: 50px;"></td>
            <td><input type="text" value="${item.met_inspeccion || ''}"></td>
            <td>
                <select>
                    <option value="MEDIBLE" ${item.categoria === 'MEDIBLE' ? 'selected' : ''}>MEDIBLE</option>
                    <option value="VISUAL" ${item.categoria === 'VISUAL' ? 'selected' : ''}>VISUAL</option>
                    <option value="" ${!item.categoria ? 'selected' : ''}></option>
                </select>
            </td>
        `;
    }

    function llenarTabla(selector, datos) {
        const tbody = document.querySelector(`${selector} tbody`);
        tbody.innerHTML = '';
        if (datos && datos.length > 0) {
            datos.forEach(item => {
                const tr = document.createElement('tr');
                tr.draggable = true;
                tr.innerHTML = crearFilaHTML(selector, item);
                tbody.appendChild(tr);
                configurarFilaDragDrop(tr, selector);
                configurarFilaInput(tr, selector);
            });
        }
        agregarFilaVacia(selector);
    }

    function agregarFilaVacia(selector) {
        const tbody = document.querySelector(`${selector} tbody`);
        const tr = document.createElement('tr');
        tr.draggable = true;
        tr.innerHTML = crearFilaHTML(selector);
        tbody.appendChild(tr);
        configurarFilaDragDrop(tr, selector);
        configurarFilaInput(tr, selector);
    }

    function configurarFilaInput(tr, selector) {
        const inputs = tr.querySelectorAll('input, select');
        inputs.forEach(input => {
            input.addEventListener('input', function() {
                const tbody = tr.parentElement;
                const lastRow = tbody.lastElementChild;
                const isLastRow = tr === lastRow;
                
                let hasValue = Array.from(inputs).some(inp => inp.value.trim() !== '');
                
                if (isLastRow && hasValue) {
                    agregarFilaVacia(selector);
                }
            });
        });
    }

    // --- Lógica Drag & Drop ---
    let draggedRow = null;
    let draggedSource = null;

    function configurarFilaDragDrop(tr, selector) {
        tr.addEventListener('dragstart', function(e) {
            draggedRow = tr;
            draggedSource = selector;
            e.dataTransfer.effectAllowed = 'move';
            tr.style.opacity = '0.5';
        });
        tr.addEventListener('dragend', function() {
            draggedRow = null;
            draggedSource = null;
            tr.style.opacity = '1';
        });
    }

    ['#tabla-caract-prov', '#tabla-caract-gen'].forEach(selector => {
        const tbody = document.querySelector(`${selector} tbody`);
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
                // Mover fila desde el otro contenedor
                let caracteristicaValue = draggedRow.querySelector('input').value;
                
                // Creamos una nueva fila adaptada al contenedor destino
                const trCopy = document.createElement('tr');
                trCopy.draggable = true;
                trCopy.innerHTML = crearFilaHTML(selector, { caracteristica: caracteristicaValue });
                
                tbody.insertBefore(trCopy, tbody.lastElementChild);
                configurarFilaDragDrop(trCopy, selector);
                configurarFilaInput(trCopy, selector);
                
                // Opcional: remover la original si se desea "mover" en vez de "copiar"
                // draggedRow.remove(); 
            }
            return false;
        });
    });

    // Inicializar tablas
    limpiarFormulario();
    habilitarCampos(false); 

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
            caracteristicas_prov: obtenerDatosTabla('#tabla-caract-prov'),
            caracteristicas_gen: obtenerDatosTabla('#tabla-caract-gen')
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
        document.querySelectorAll(`${selector} tbody tr`).forEach(tr => {
            const inputs = tr.querySelectorAll('input, select');
            if (inputs.length > 0 && inputs[0].value.trim() !== '') {
                datos.push({
                    caracteristica: inputs[0].value.trim(),
                    mas: inputs[1].value.trim(),
                    menos: inputs[2].value.trim(),
                    met_inspeccion: inputs[3].value.trim(),
                    categoria: inputs[4].value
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
