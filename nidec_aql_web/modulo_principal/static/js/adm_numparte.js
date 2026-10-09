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
            tabla.style.display = 'none';
            tabla.removeAttribute('data-categoria-activa');
            const botones = tabla.parentElement.querySelectorAll('.btn-filtro-cat');
            botones.forEach(b => {
                b.classList.remove('btn-primario');
                b.classList.add('btn-secundario');
            });
            agregarFilaVacia(selector);
        });
    }

    btnNuevoNP.addEventListener('click', function() {
        if (modo !== 'nuevo' && !confirm('¿Desea cambiar a Nuevo NP? Los datos no guardados se perderán.')) return;
        modo = 'nuevo';
        if (cajaNuevoAql) cajaNuevoAql.style.display = 'none';
        limpiarFormulario();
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

    function crearFilaHTML(tablaId, item = {}) {
        return `
            <td><input type="text" value="${item.caracteristica || ''}" placeholder="Característica"></td>
            <td><input type="text" value="${item.mas !== null && item.mas !== undefined ? item.mas : ''}" style="width: 50px;"></td>
            <td><input type="text" value="${item.menos !== null && item.menos !== undefined ? item.menos : ''}" style="width: 50px;"></td>
            <td><input type="text" value="${item.met_inspeccion || ''}"></td>
            <td style="display:none;">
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
                tr.innerHTML = crearFilaHTML(selector, item);
                tbody.appendChild(tr);
                configurarFilaDragDrop(tr, selector);
                configurarFilaInput(tr, selector);
            });
        }
        agregarFilaVacia(selector);
        aplicarFiltroCategoria(selector);
    }

    function agregarFilaVacia(selector) {
        const tbody = document.querySelector(`${selector} tbody`);
        const tr = document.createElement('tr');
        tr.draggable = true;
        const tabla = document.querySelector(selector);
        const categoriaActiva = tabla.dataset.categoriaActiva || '';
        tr.innerHTML = crearFilaHTML(selector, { categoria: categoriaActiva });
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

    function aplicarFiltroCategoria(selector) {
        const tabla = document.querySelector(selector);
        const categoriaActiva = tabla.dataset.categoriaActiva;
        if (!categoriaActiva) return;

        let tbody = tabla.querySelector('tbody');
        let filas = tbody.querySelectorAll('tr');
        let tieneFilaVacia = false;

        filas.forEach(tr => {
            const select = tr.querySelector('.select-categoria');
            if (select) {
                if (select.value === categoriaActiva) {
                    tr.style.display = '';
                    const inputs = tr.querySelectorAll('input');
                    if (inputs.length > 0 && inputs[0].value.trim() === '') {
                        tieneFilaVacia = true;
                    }
                } else if (!select.value && Array.from(tr.querySelectorAll('input')).every(inp => inp.value.trim() === '')) {
                    select.value = categoriaActiva;
                    tr.style.display = '';
                    tieneFilaVacia = true;
                } else {
                    tr.style.display = 'none';
                }
            }
        });

        if (!tieneFilaVacia) {
            agregarFilaVacia(selector);
        }
    }

    document.querySelectorAll('.btn-filtro-cat').forEach(btn => {
        btn.addEventListener('click', function() {
            const tablaSelector = this.dataset.tabla;
            const categoria = this.dataset.cat;
            const tabla = document.querySelector(tablaSelector);
            
            const botonesGrupo = this.parentElement.querySelectorAll('.btn-filtro-cat');
            botonesGrupo.forEach(b => {
                b.classList.remove('btn-primario');
                b.classList.add('btn-secundario');
            });
            this.classList.remove('btn-secundario');
            this.classList.add('btn-primario');

            tabla.dataset.categoriaActiva = categoria;
            tabla.style.display = 'table';
            
            aplicarFiltroCategoria(tablaSelector);
        });
    });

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
                const tabla = document.querySelector(selector);
                const categoriaActiva = tabla.dataset.categoriaActiva || draggedRow.querySelector('.select-categoria').value;
                
                // Creamos una nueva fila adaptada al contenedor destino
                const trCopy = document.createElement('tr');
                trCopy.draggable = true;
                trCopy.innerHTML = crearFilaHTML(selector, { caracteristica: caracteristicaValue, categoria: categoriaActiva });
                
                tbody.insertBefore(trCopy, tbody.lastElementChild);
                configurarFilaDragDrop(trCopy, selector);
                configurarFilaInput(trCopy, selector);
                
                if (tabla.dataset.categoriaActiva && tabla.dataset.categoriaActiva !== categoriaActiva) {
                    trCopy.style.display = 'none';
                }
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
