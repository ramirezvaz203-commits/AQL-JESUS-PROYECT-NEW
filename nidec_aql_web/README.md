# Nidec Motores Reynosa &bull; Sistema de Control de Calidad AQL

Sistema web modular desarrollado en **Django** para la gestión integral de recepción de almacén, muestreo militar/industrial **AQL C=0**, auditoría dimensional y visual de números de parte, visualización de planos de ingeniería en PDF y emisión de etiquetas en impresoras industriales Zebra.

---

## 🏛 Arquitectura y Estructura del Proyecto

El proyecto está organizado de forma desacoplada en aplicaciones modulares especializadas:

```text
nidec_aql_web/
│
├── nidec_aql_web/              # Configuración central del proyecto
│   ├── settings.py             # Ajustes globales, base de datos y servicios externos
│   ├── urls.py                 # Enrutador principal del sistema
│   ├── wsgi.py / asgi.py       # Puntos de entrada para servidores web
│   └── __init__.py
│
├── main/                       # Panel de navegación general
│   ├── views.py                # Menú principal y accesos rápidos
│   └── templates/main/         # Vista inicial corporativa
│
├── recepcion/                  # Recepción de almacén e importaciones
│   ├── models.py               # HistRecibos (tblrec_histrecibos)
│   ├── views.py                # Carga masiva de Excel (openpyxl/pandas) y edición AJAX
│   ├── urls.py                 # Rutas de recepción y API inline
│   ├── static/recepcion/       # Estilos y JS interactivo (Enter/Blur AJAX)
│   └── templates/recepcion/    # Panel con dropzone y tabla interactiva de 9 columnas
│
├── listado/                    # Cola operativa de materiales
│   ├── models.py               # MaterialInspec (tblrec_materialinspeccion)
│   ├── views.py                # Asignación y captura inicial del auditor
│   ├── urls.py                 # Rutas del listado
│   └── templates/listado/      # Interfaz de asignación por auditor
│
├── modulo_principal/           # Núcleo de inspección y administración AQL
│   ├── models.py               # caracteristicas y herramientas
│   ├── utils.py                # Matriz matemática de muestreo AQL C=0
│   ├── views_principal.py      # Prioridades asignadas en inspección
│   ├── views_inspeccion.py     # Auditoría dimensional, visual, visor PDF y Zebra
│   ├── views_adm_numparte.py   # CRUD y configuración de números de parte
│   ├── urls.py                 # Enrutamiento de sub-módulos y APIs
│   ├── static/                 # Estilos y scripts por módulo
│   └── templates/              # Vistas de inspección, medición y matriz AQL
│
├── registro_inspeccion/        # Histórico y trazabilidad
│   ├── models.py               # RegistroInspeccion (tblrec_registros)
│   ├── views.py                # Búsqueda y filtrado dinámico de inspecciones
│   ├── urls.py                 # Rutas de historial
│   └── templates/              # Tabla de registros concluidos
│
├── .env.example                # Plantilla de variables de entorno
├── .gitignore                  # Reglas de exclusión para Git
├── requirements.txt            # Dependencias categorizadas de Python
└── manage.py                   # Utilidad CLI de Django
```

---

## 🔄 Flujo Operativo del Sistema

```
[1. Recepción]      Excel de Almacén (.xlsx/.xls) ──> tblrec_histrecibos (Respaldo)
        │                                         └──> tblrec_materialinspeccion (Cola)
        ▼
[2. Asignación]     Auditor selecciona el lote y captura fecha/cantidad en sesión
        │
        ▼
[3. Inspección AQL] Muestreo dinámico C=0 ──> Mediciones físicas y visuales
        │                                 ──> Consulta de plano técnico en red UNC (.pdf)
        ▼
[4. Dictamen]       Aprobado / Rechazado ──> Emisión de etiqueta física (Zebra ZPL TCP/IP)
        │                                ──> Respaldo en tblrec_registros
        ▼
[5. Trazabilidad]   Historial auditable con búsqueda por lote, inspector y orden
```

---

## ⚙ Requisitos y Servicios Externos

1. **Base de Datos:**
   - Servidor **MySQL** con la base de datos `programa_aql`.
   - Tablas principales: `tblrec_histrecibos`, `tblrec_materialinspeccion`, `tblrec_caracteristicas`, `tblrec_registros`, `tbl_herramientas`.

2. **Planos Técnicos de Ingeniería (PDF):**
   - Servidor de archivos o recurso compartido UNC:
     `\\daluseqxvpfs01\Quality_Site\FRONTPAGE\CALIDAD\EspecificacionesGA\Dibujos`

3. **Impresora Industrial Zebra:**
   - Comunicación por Socket TCP/IP directo puerto `9100`:
     - IP predeterminada: `10.112.137.70`

---

## 🚀 Instalación y Puesta en Marcha

### 1. Activar el Entorno Virtual
Desde la raíz del proyecto:
```powershell
# En Windows (PowerShell)
..\entorno_aql\Scripts\activate
```

### 2. Instalar Dependencias
```powershell
pip install -r requirements.txt
```

### 3. Verificar Configuración
```powershell
python manage.py check
```

### 4. Iniciar el Servidor de Desarrollo
```powershell
python manage.py runserver 0.0.0.0:8000
```
Acceder mediante el navegador web en `http://localhost:8000/`.

