# Maverick Comic Collection API (comicstore)

* Nombre: Samuel Andres Pantoja Alfonso
* Código: 67001645
* Título: Maverick Comic Collection API (`comicstore`)
* Tema: Sistema web y API RESTful para gestión de inventario, ventas y analíticas comparativas en una tienda de cómics.
* Objetivo: Desarrollar una plataforma web modular en FastAPI conectada a PostgreSQL en la nube que permita gestionar ejemplares con soporte multimedia, clientes y transacciones de compra con control automático de inventario, enriqueciendo la toma de decisiones mediante el cruce con un dataset externo del mercado.
* Repo GitHub: https://github.com/jetstrsam/comicstore
* URL Despliegue: https://comicstore-wokl.onrender.com

---

## Descripción y Características Principales

* Arquitectura Modular en FastAPI: Separación de responsabilidades en modelos (`models/`), enrutadores (`routers/`), capa de persistencia (`db.py`), vistas (`templates/`) y estilos (`static/`).
* Base de Datos Relacional en la Nube: Persistencia en PostgreSQL (Neon) mediante SQLModel con relaciones 1:N (`Customer` $\rightarrow$ `Buys`) y N:M (`Buys` $\leftrightarrow$ `Issue` a través de `BuysIssueLink`).
* Reglas de Negocio Automatizadas: Validación de disponibilidad y stock antes de registrar compras, cálculo automático de totales, descuento de inventario en ventas y restauración automática al anular una compra.
* Negociación de Contenido (`HTML` / `JSON`): Las rutas principales responden con interfaces web renderizadas con Jinja2 cuando reciben `Accept: text/html` y con estructuras JSON puras para clientes API o Swagger (`/docs`).
* Analítica y Dataset Externo (`/analytics`): Cruce en tiempo real entre el inventario y precios de la tienda frente a un dataset externo de referencia del mercado (`data/market_benchmark.csv`), generando hallazgos estratégicos y gráficas interactivas con Chart.js.

---

## Estructura del Proyecto

```text
comicstore/
├── data/
│   └── market_benchmark.csv      # Dataset externo de precios y demanda del mercado
├── models/
│   ├── __init__.py               # Exportación centralizada de modelos y esquemas
│   ├── buys.py                   # Modelo Buys y esquemas de creación/actualización
│   ├── buys_issue_link.py        # Tabla intermedia N:M entre compras y cómics
│   ├── issue.py                  # Modelo Issue (cómics y multimedia)
│   └── user.py                   # Modelo Customer (clientes)
├── routers/
│   ├── __init__.py
│   ├── buys_router.py            # Endpoints CRUD y formularios de compras
│   ├── issues.py                 # Endpoints CRUD, buscador y formularios de catálogo
│   └── users.py                  # Endpoints CRUD y formularios de clientes
├── static/
│   └── css/
│       └── style.css             # Estilos responsivos (Desktop, Tablet y Móvil)
├── templates/
│   ├── analytics.html            # Vista de cruce con dataset externo y hallazgos
│   ├── base.html                 # Plantilla semántica base (header, nav, main, footer)
│   ├── buys.html                 # Gestión y registro de ventas
│   ├── index.html                # Dashboard principal con KPIs y gráficas Chart.js
│   ├── issues.html               # Catálogo multimedia y formulario de ejemplares
│   └── users.html                # Gestión de clientes
├── .gitignore
├── db.py                         # Configuración de motor SQLAlchemy/SQLModel y SessionDep
├── main.py                       # Punto de entrada FastAPI, dashboard (/) y /analytics
└── requirements.txt              # Dependencias del proyecto
```
---

## Instrucciones de Instalación

---
Para la instalación del proyecto para su uso local.

1. Clonar el repositorio en una carpeta local:
```text
   git clone [https://github.com/jetstrsam/comicstore.git](https://github.com/jetstrsam/comicstore.git)
   cd comicstore
```

2. Crear y activar un entorno virtual en python:
```text
    python -m venv .venv
    # Para Windows (PowerShell):
    .venv\Scripts\Activate.ps1
    # Para Linux / macOS:
    source .venv/bin/activate
```

4. Instalar las dependencias mediante los requerimientos en el .txt:
```text
    pip install -r requirements.txt
```

6. Configurar las variables de entorno creando un archivo ".env" en la raíz del proyecto y escribiendo en dicho archivo:
```text
   DATABASE_URL="postgresql+psycopg://usuario:password@host.neon.tech/neondb?sslmode=require"
```

8. Ejecutar el servidor de depuración con fastapi:
```text
   fastapi dev main.py
```
---
## Diagramas técnicos
---

### Diagrama de clases
Representa las entidades de dominio en SQLModel, sus atributos, tipos de datos y métodos de negocio:

```mermaid
classDiagram
    class Customer {
        +int id
        +str name
        +str email
        +str telefono
        +str direccion
        +str membresia
        +list~Buys~ buys
    }

    class Issue {
        +int id
        +str titulo
        +str editorial
        +int numero
        +float precio
        +int stock
        +str imagen_url
        +bool esta_activo
        +list~Buys~ buys
    }

    class Buys {
        +int id
        +int customer_id
        +datetime fecha
        +float total
        +Customer customer
        +list~Issue~ issues
    }

    class BuysIssueLink {
        +int buys_id
        +int issue_id
        +int cantidad
    }

    Customer "1" --> "0..*" Buys : realiza
    Buys "1" --> "1..*" BuysIssueLink : detalla
    Issue "1" --> "0..*" BuysIssueLink : incluido en
```

### Diagrama de modelos
```mermaid
erDiagram
    CUSTOMER ||--o{ BUYS : "realiza (1:N)"
    BUYS ||--|{ BUYSISSUELINK : "contiene"
    ISSUE ||--o{ BUYSISSUELINK : "asociado a"

    CUSTOMER {
        int id PK
        string name
        string email
        string telefono
        string direccion
        string membresia
    }

    ISSUE {
        int id PK
        string titulo
        string editorial
        int numero
        float precio
        int stock
        string imagen_url
        boolean esta_activo
    }

    BUYS {
        int id PK
        int customer_id FK
        datetime fecha
        float total
    }

    BUYSISSUELINK {
        int buys_id PK, FK
        int issue_id PK, FK
        int cantidad
    }
```


### Diagrama de actividades

```mermaid
flowchart TD
    A([Inicio: Solicitud de Compra]) --> B[Recibir customer_id, issue_id y cantidad]
    B --> C{¿Cliente existe y cómic está activo?}
    C -- No --> D[Retornar error 400/404 con mensaje descriptivo]
    D --> Z([Fin])
    C -- Sí --> E{¿Stock disponible >= cantidad?}
    E -- No --> F[Alertar stock insuficiente sin alterar BD]
    F --> Z
    E -- Sí --> G[Descontar cantidad del stock de Issue]
    G --> H[Calcular total = precio * cantidad]
    H --> I[Crear registro en tabla Buys]
    I --> J[Insertar detalle en tabla pivote BuysIssueLink]
    J --> K[Confirmar transacción commit en PostgreSQL]
    K --> L{¿Cliente acepta text/html?}
    L -- Sí --> M[Redirigir 303 a /buys/]
    L -- No --> N[Retornar objeto Buy en JSON 201]
    M --> Z
    N --> Z
```

### Diagrama de despliegue
```mermaid
flowchart LR
    subgraph Cliente["Dispositivo del Usuario (PC / Tablet / Móvil)"]
        Browser["Navegador Web (HTML5 / CSS3 / Chart.js)"]
        APIClient["Cliente REST / Swagger UI"]
    end

    subgraph Render["Nube PaaS: Render (Web Service)"]
        Uvicorn["Servidor ASGI (Uvicorn + FastAPI)"]
        Jinja["Motor de Plantillas Jinja2"]
        CSV["Dataset Externo (data/market_benchmark.csv)"]
    end

    subgraph Neon["Nube DBaaS: Neon"]
        Postgres[("PostgreSQL 16 (Tablas Relacionales)")]
    end

    Browser -- "HTTPS (Accept: text/html)" --> Uvicorn
    APIClient -- "HTTPS (Accept: application/json)" --> Uvicorn
    Uvicorn <--> Jinja
    Uvicorn <-- "Lectura CSV" --> CSV
    Uvicorn <-- "SQLModel / Psycopg3 (SSL)" --> Postgres
```

### Diagrama de Endpoints
```mermaid
flowchart LR
    API["FastAPI App (comicstore)"]

    API --> R1["/ (Dashboard)"]
    R1 --> R1A["GET / → KPIs y Gráficas (HTML / JSON)"]

    API --> R2["/analytics (Mercado)"]
    R2 --> R2A["GET /analytics → Cruce CSV vs BD (HTML / JSON)"]

    API --> R3["/issues (Catálogo)"]
    R3 --> R3A["GET /issues/?q= → Listar y Buscar (HTML / JSON)"]
    R3 --> R3B["POST /issues/ y /form → Crear cómic con portada"]
    R3 --> R3C["GET / PATCH / DELETE /issues/{id} → Consultar, Editar e Inactivar"]

    API --> R4["/customers (Clientes)"]
    R4 --> R4A["GET /customers/ → Listar (HTML / JSON)"]
    R4 --> R4B["POST /customers/ y /form → Registrar cliente"]
    R4 --> R4C["GET / PATCH / DELETE /customers/{id} → CRUD individual"]

    API --> R5["/buys (Ventas)"]
    R5 --> R5A["GET /buys/ → Historial (HTML / JSON)"]
    R5 --> R5B["POST /buys/ y /form → Registrar venta y descontar stock"]
    R5 --> R5C["GET / DELETE /buys/{id} → Consultar o anular y restaurar stock"]
```
