# Nidec Motores Reynosa &bull; Sistema de Control de Calidad AQL

Plataforma web industrial desarrollada en **Django** para la gestión integral de recepción de almacén, muestreo estadístico de aceptación cero (**AQL C=0**), motor autónomo de salteo dinámico (**Skip-Lot ISO 2859-3**), auditoría dimensional y visual por número de parte, control de herramientas de medición, consulta de planos técnicos de ingeniería en PDF, emisión de etiquetas físicas en impresoras **Zebra (ZPL)**, generación de formato **FIR-001** y trazabilidad auditable con control de acceso basado en roles (**RBAC**) multi-planta (**10 Reynosa / 20 Embraco Monterrey**).

---

## 🏛 Arquitectura y Estructura del Proyecto

El sistema está diseñado bajo una arquitectura modular desacoplada en **6 aplicaciones especializadas**:

```text
nidec_aql_web/
│
├── nidec_aql_web/                  # Configuración central del proyecto
│   ├── settings.py                 # Ajustes globales, BD MySQL, sesiones de 8h, LOCAL_TIME_ZONE y servicios
│   ├── timezone_utils.py           # Conversión segura UTC -> hora local operativa (America/Monterrey)
│   ├── urls.py                     # Enrutador raíz del sistema y redirección de favicon
│   ├── wsgi.py / asgi.py           # Puntos de entrada para despliegue en servidores web
│   └── __init__.py
│
├── main/                           # Núcleo, Autenticación, Seguridad RBAC y Dashboard
│   ├── models.py                   # ModuloPermisos (RBAC) y PerfilUsuario (Planta 10/20)
│   ├── decorators.py               # Decoradores @permiso_modulo_requerido y @requiere_gerente_o_supervisor
│   ├── views.py                    # Login por NMC, Dashboard, Gestión de Cuentas y Auditoría
│   ├── urls.py                     # Rutas de sesión, menú principal y administración de usuarios
│   ├── management/commands/
│   │   └── setup_seguridad.py      # Comando CLI para inicializar roles, permisos y superusuario
│   ├── static/                     # Estilos corporativos y soporte global de Modo Oscuro (Dark Mode)
│   └── templates/main/             # Vistas de Login, Menú Principal y Gestión de Cuentas
│
├── recepcion/                      # Recepción de Almacén, Importación y Exportación Excel
│   ├── models.py                   # HistRecibos (tblrec_histrecibos)
│   ├── views.py                    # Previsualización e importación Excel, edición inline AJAX y exportación
│   ├── urls.py                     # Rutas del panel y endpoints AJAX de recepción
│   ├── static/recepcion/           # Estilos y lógica interactiva de pre-carga y edición en tabla
│   └── templates/recepcion/        # Panel de recepción con dropzone, pre-análisis por fila y filtros
│
├── listado_inspeccion/             # Cola Operativa, Prioridades y Estación de Auditoría AQL C=0
│   ├── models.py                   # MaterialInspec (tblrec_materialinspeccion) y ColaInspeccion (tblrec_colainspeccion)
│   ├── utils.py                    # Matriz AQL C=0, resolución de planta, buscador UNC de PDFs y PPMs
│   ├── views_listado.py            # Selección y activación de materiales por planta asignada al usuario (10/20)
│   ├── views_prioridades.py        # Cola persistente de prioridades asignadas segmentada por planta
│   ├── views_inspeccion.py         # Estación de medición dimensional/visual, Skip-Lot, Sub-ID, visor PDF y cierre
│   ├── views_impresion.py          # Generador gráfico/ZPL y cliente TCP/IP (:9100) para etiquetas Zebra FIR-004
│   ├── urls.py                     # Rutas de cola, prioridades, estación de inspección e impresión
│   ├── static/listado_inspeccion/  # Hojas de estilo y scripts de inspección, mediciones y visuales
│   └── templates/listado_inspeccion/ # Interfaces de listado, prioridades, estación AQL, mediciones y visuales
│
├── adm_numeros/                    # Administración de Números de Parte y Motor Skip-Lot ISO 2859-3
│   ├── models.py                   # tblrec_catalogonp, tblrec_partprov, tblrec_caracteristicas, herramientas
│   ├── services_skiplot.py         # Motor autónomo Skip-Lot ISO 2859-3 y cierre automático con planta/Sub-ID
│   ├── views.py                    # CRUD AJAX de números de parte, proveedores, AQL y características
│   ├── management/commands/
│   │   └── migrar_caracteristicas_minmax.py # Migración de cotas Max-Min heredadas
│   ├── urls.py                     # Rutas y APIs de autocompletado, guardado y evaluación Skip-Lot
│   ├── static/adm_numeros/         # Estilos y scripts del administrador y visor de matriz AQL
│   └── templates/adm_numeros/      # Panel de configuración de partes y tabla interactiva AQL C=0
│
├── reportes/                       # Reportes, Historial Auditable, FIR-001 y Trazabilidad
│   ├── models.py                   # RegistroInspeccion (con Planta y Sub_Id), DetalleInspeccion, FolioFir001, ConsecutivoRechazo
│   ├── fir001.py                   # Generación de formato Excel FIR-001 y envío por correo corporativo
│   ├── views.py                    # Filtros avanzados (Planta, Sub-ID, Parte, etc.), KPIs, edición, Excel y reimpresión
│   ├── management/commands/
│   │   └── cargar_consecutivo_rechazos.py # Carga inicial del histórico consecutivo de rechazos
│   ├── urls.py                     # Rutas de consulta histórica, FIR-001, consecutivo y exportación
│   ├── static/reportes/            # Estilos y scripts interactivos de reportes y modales
│   └── templates/reportes/         # Interfaz de historial, detalles por característica y consecutivo de rechazos
│
├── herramientas/                   # Catálogo e Inventario de Instrumentos de Medición
│   ├── models.py                   # Modelo herramientas (tbl_herramientas) y auto-migración de esquema
│   ├── views.py                    # Panel KPI y CRUD AJAX de instrumentos y fechas de calibración
│   ├── urls.py                     # Rutas del catálogo y APIs de actualización
│   ├── static/herramientas/        # Estilos y scripts interactivos del inventario de instrumentos
│   └── templates/herramientas/     # Panel de gestión de herramientas de Inspección Recibos
│
├── .env.example                    # Plantilla de variables de entorno
├── requirements.txt                # Dependencias categorizadas de Python
└── manage.py                       # Utilidad CLI de Django
```

---

## 🔄 Flujo Operativo del Sistema

```text
[1. Recepción]        Pre-análisis de Excel (.xlsx/.xls) con asignación por fila de Prioridad y Planta (10/20)
         │            ├──> tblrec_histrecibos (Respaldo histórico crudo)
         │            └──> tblrec_materialinspeccion (Cola operativa de recibos con Tipo = 10/20)
         ▼
[2. Activación]       Auditor visualiza y confirma lotes de su Planta asignada (10 Reynosa / 20 Embraco Mty)
         │            └──> tblrec_colainspeccion (Cola centralizada en BD con Sub-ID aleatorio de 6 dígitos)
         ▼
[3. Motor Skip-Lot]   Evaluación autónoma ISO 2859-3 por Parte + Proveedor (tblrec_partprov):
         │            ├──> Fase SKIP_LOT: Liberación directa a inventario ("SKIPLOT") conservando Planta y Sub-ID
         │            └──> Fase CALIFICANDO / INTERRUMPIDO / Auditoría Sorpresa: Pasa a [4]
         ▼
[4. Inspección AQL]   Muestreo dinámico C=0 (obtener_muestra_aql):
         │            ├──> Captura directa dimensional/visual sin alertas bloqueantes y corrección en tabla en vivo
         │            ├──> Validación de límites LIE/LSE, instrumento asignado y consulta de plano PDF en red UNC
         │            └──> Cálculo automático de PPMs (Medibles, Visuales y Totales)
         ▼
[5. Dictamen y Zebra] ACEPTADO / RECHAZADO (con captura de OR, Desviación o SCAR)
         │            ├──> Actualización automática de racha y fase Skip-Lot del proveedor
         │            ├──> Emisión de etiquetas físicas FIR-004 en impresora Zebra (TCP/IP :9100)
         │            └──> Registro definitivo en tblrec_registros (incluyendo Planta y Sub_Id) y baja de colas
         ▼
[6. Trazabilidad]     Consulta histórica filtrable por Planta (Todas / 10 Reynosa / 20 Embraco Mty) y Sub-ID,
                      exportación a Excel (.xlsx), formato FIR-001, reimpresión Zebra y bitácora en django_admin_log
```

---

## 🔐 Seguridad RBAC y Soporte Multi-Planta

El sistema implementa autenticación nativa mediante **NMC (Número de Empleado)** y control de acceso basado en roles (**RBAC**) junto con segmentación operativa por planta (`PerfilUsuario`):

- **Plantas Soportadas:**
  - `10` — **Planta Reynosa**
  - `20` — **Planta Embraco Monterrey**

- **Roles Predefinidos (`auth_group`):**

| Rol | Módulos y Permisos Asignados |
| :--- | :--- |
| **Almacen** | Recepción e Importación (`acceso_recepcion`), Reportes (`acceso_reportes`), Herramientas (`acceso_herramientas`) |
| **Auditor** | Listado y Estación AQL (`acceso_listado`), Activar Prioridades (`acceso_activar`), Reportes (`acceso_reportes`), Herramientas (`acceso_herramientas`) |
| **Gerente/Supervisor** | Recepción, Listado AQL, Activar Prioridades, Adm. Números de Parte (`acceso_principal`), Reportes, Herramientas |
| **Administrador** | Acceso total a todos los módulos + Gestión de Cuentas y Auditoría (`gestionar_cuentas`) |

> También es posible asignar permisos granulares personalizados por usuario desde el módulo **Gestión de Cuentas**. Todas las acciones críticas (accesos, altas/bajas de cuentas, cambios de dictamen, salteos y ajustes de catálogo) quedan registradas en `django_admin_log`.

---

## 🗄 Base de Datos y Servicios Externos

### 1. Base de Datos MySQL / MariaDB (`programa_aql`)
Tablas principales utilizadas por el sistema:
- `tblrec_histrecibos`: Respaldo histórico de importaciones de almacén.
- `tblrec_materialinspeccion`: Lotes pendientes de ingreso a inspección (`Tipo` = `10` o `20`).
- `tblrec_colainspeccion`: Cola activa y progreso en tiempo real de lotes asignados (`id_subitem` de 6 dígitos).
- `tblrec_catalogonp`: Catálogo maestro de números de parte y nivel de ingeniería (`Num_ECO`).
- `tblrec_partprov`: Relación Parte-Proveedor, niveles AQL (originales y actuales) y máquina de estados **Skip-Lot ISO 2859-3**.
- `tblrec_caracteristicas`: Especificaciones dimensionales (`mas`, `menos`, `valor_nominal`) y visuales por número de parte.
- `tblrec_registros`: Historial auditable de inspecciones concluidas, defectos, PPMs, `Planta` y `Sub_Id` (6 dígitos).
- `tblrec_inspecciones`, `tblrec_fir001_folios`, `tblrec_consecutivo_rechazos`: Detalle por característica, folios FIR-001 e histórico de rechazos.
- `tbl_herramientas`: Catálogo de instrumentos de medición y unidades disponibles en recibos.
- `tbl_usuario_perfil` + tablas nativas de Django (`auth_user`, `auth_group`, `auth_permission`, `django_admin_log`, `django_session`).

### 2. Servidor de Planos Técnicos de Ingeniería (PDF)
- Recurso compartido en red UNC (configurable vía `RUTA_DIBUJOS`):
  `\\daluseqxvpfs01\Quality_Site\FRONTPAGE\CALIDAD\EspecificacionesGA\Dibujos`
- Búsqueda optimizada con caché en memoria (TTL) y coincidencia inteligente por prefijo de número de parte.

### 3. Impresora Industrial Zebra (ZPL)
- Comunicación directa por Socket TCP/IP en el puerto `9100` (configurable vía `IP_IMPRESORA_ZEBRA` y `PUERTO_IMPRESORA_ZEBRA`, por defecto `10.112.137.70:9100`).
- Emisión de etiquetas de liberación formato **FIR-004** con soporte para tamaños `76x50` (predeterminado), `80x54`, `2.5x1.5` y `2x1.25` (`TAMANO_ETIQUETA_ZEBRA`).

---

## 🚀 Instalación y Puesta en Marcha

### 1. Activar el Entorno Virtual
Desde la carpeta `nidec_aql_web`:
```powershell
# En Windows (PowerShell)
..\entorno_aql\Scripts\activate
```

### 2. Instalar Dependencias
```powershell
pip install -r requirements.txt
```

### 3. Configurar Variables de Entorno (Opcional)
Copie `.env.example` a `.env` y ajuste las credenciales de base de datos, ruta UNC de dibujos e IP de la impresora Zebra según el entorno de planta.

### 4. Aplicar Migraciones e Inicializar Seguridad RBAC
```powershell
python manage.py migrate
python manage.py setup_seguridad --nmc ADMIN01 --password "Nidec2026*" --nombre "Administrador Calidad"
```

### 5. Verificar Estado del Proyecto y Ejecutar Pruebas
```powershell
python manage.py check
python manage.py test
```

### 6. Iniciar el Servidor de Desarrollo
```powershell
python manage.py runserver 0.0.0.0:8000
```
Acceder mediante el navegador web en `http://localhost:8000/`.
