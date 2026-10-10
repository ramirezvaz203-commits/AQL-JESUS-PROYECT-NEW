document.addEventListener('DOMContentLoaded', function() {
    const btnNuevoNP = document.getElementById('btn-nuevo-np');
    const btnEditarNP = document.getElementById('btn-editar-np');
    const numParteInput = document.getElementById('num_parte');
    const proveedorInput = document.getElementById('proveedor');
    const descripcionInput = document.getElementById('descripcion');
    const ecoInput = document.getElementById('eco');
    const aqlMedibleInput = document.getElementById('aql_medible');
    const aqlVisualInput = document.getElementById('aql_visual');
    const cajaNuevoAql = document.getElementById('caja-nuevo-aql');
    const nuevoAqlMedibleInput = document.getElementById('nuevo_aql_medible');
    const nuevoAqlVisualInput = document.getElementById('nuevo_aql_visual');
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
        if (nuevoAqlMedibleInput) nuevoAqlMedibleInput.value = '';
        if (nuevoAqlVisualInput) nuevoAqlVisualInput.value = '';
        ['#tabla-caract-prov', '#tabla-caract-gen'].forEach(selector => {
            const tabla = document.querySelector(selector);
            tabla.querySelector('tbody').innerHTML = '';
            tabla.style.display = 'table';
        });
    }

    btnNuevoNP.addEventListener('click', function() {
        if (modo !== 'nuevo' && !confirm('¿Desea cambiar a Nuevo NP? Los datos no guardados se perderán.')) return;
        modo = 'nuevo';
        if (cajaNuevoAql) cajaNuevoAql.style.display = 'none';
        limpiarFormulario();
        ['#tabla-caract-prov', '#tabla-caract-gen'].forEach(selector => agregarFilaVacia(selector));
        habilitarCampos(true);
        numParteInput.focus();
    });

    btnEditarNP.addEventListener('click', function() {
        modo = 'editar';
        if (cajaNuevoAql) cajaNuevoAql.style.display = 'flex';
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
        
        if (modo === 'editar') {
            aqlMedibleInput.disabled = true;
            aqlVisualInput.disabled = true;
        } else {
            aqlMedibleInput.disabled = !habilitar;
            aqlVisualInput.disabled = !habilitar;
        }
        
        if (nuevoAqlMedibleInput) nuevoAqlMedibleInput.disabled = !habilitar;
        if (nuevoAqlVisualInput) nuevoAqlVisualInput.disabled = !habilitar;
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
                    aqlMedibleInput.value = data.aql_medible !== null && data.aql_medible !== undefined && data.aql_medible !== '' ? parseFloat(data.aql_medible).toFixed(3) : '';
                    aqlVisualInput.value = data.aql_visual !== null && data.aql_visual !== undefined && data.aql_visual !== '' ? parseFloat(data.aql_visual).toFixed(3) : '';
                    
                    descripcionInput.disabled = false;
                    ecoInput.disabled = false;
                    if (nuevoAqlMedibleInput) nuevoAqlMedibleInput.disabled = false;
                    if (nuevoAqlVisualInput) nuevoAqlVisualInput.disabled = false;

                    llenarTabla('#tabla-caract-prov', data.caracteristicas_prov);
                    llenarTabla('#tabla-caract-gen', data.caracteristicas_gen);
                });
        }
    });

    function crearFilaHTML(tablaId, item = {}, isNew = false) {
        let masVal = isNew ? '' : (item.mas !== null && item.mas !== undefined && item.mas !== '' ? item.mas : 'N/A');
        let menosVal = isNew ? '' : (item.menos !== null && item.menos !== undefined && item.menos !== '' ? item.menos : 'N/A');
        let metVal = isNew ? '' : (item.met_inspeccion !== null && item.met_inspeccion !== undefined && item.met_inspeccion !== '' ? item.met_inspeccion : 'N/A');
        
        return `
            <td><input type="text" value="${item.caracteristica || ''}" placeholder="Característica"></td>
            <td><input type="text" value="${masVal}" style="width: 50px;"></td>
            <td><input type="text" value="${menosVal}" style="width: 50px;"></td>
            <td><input type="text" value="${metVal}"></td>
            <td>
                <select class="select-categoria">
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
                tr.innerHTML = crearFilaHTML(selector, item, false);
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
        tr.innerHTML = crearFilaHTML(selector, {}, true);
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
                const inputs = draggedRow.querySelectorAll('input, select');
                const caracteristicaValue = inputs[0].value;
                const masValue = inputs[1].value;
                const menosValue = inputs[2].value;
                const metValue = inputs[3].value;
                const categoriaValue = inputs[4].value;
                
                // Creamos una nueva fila adaptada al contenedor destino
                const trCopy = document.createElement('tr');
                trCopy.draggable = true;
                trCopy.innerHTML = crearFilaHTML(selector, { 
                    caracteristica: caracteristicaValue, 
                    mas: masValue,
                    menos: menosValue,
                    met_inspeccion: metValue,
                    categoria: categoriaValue 
                }, false);
                
                tbody.insertBefore(trCopy, tbody.lastElementChild);
                configurarFilaDragDrop(trCopy, selector);
                configurarFilaInput(trCopy, selector);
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
            aql_medible: (modo === 'editar' && nuevoAqlMedibleInput && nuevoAqlMedibleInput.value) ? nuevoAqlMedibleInput.value : aqlMedibleInput.value,
            aql_visual: (modo === 'editar' && nuevoAqlVisualInput && nuevoAqlVisualInput.value) ? nuevoAqlVisualInput.value : aqlVisualInput.value,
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
                    mas: inputs[1].value.trim() === 'N/A' ? '' : inputs[1].value.trim(),
                    menos: inputs[2].value.trim() === 'N/A' ? '' : inputs[2].value.trim(),
                    met_inspeccion: inputs[3].value.trim() === 'N/A' ? '' : inputs[3].value.trim(),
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
