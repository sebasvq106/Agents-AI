# Agentia — Plataforma de Agentes IA

SaaS multi-tenant de agentes de inteligencia artificial. El primer producto es **BarberAI**: los clientes de una barbería mandan un mensaje por WhatsApp y el agente agenda citas automáticamente en Google Calendar.

---

## Requisitos previos

Antes de empezar, instalá estas herramientas en tu máquina:

| Herramienta | Para qué sirve | Descarga |
|---|---|---|
| Python 3.12+ | Correr la aplicación | https://python.org |
| Docker Desktop | Correr PostgreSQL y Redis localmente | https://docker.com/products/docker-desktop |
| Git | Control de versiones | https://git-scm.com |

---

## Levantar el proyecto por primera vez

### 1. Clonar el repositorio

```bash
git clone <url-del-repo>
cd agentia
```

### 2. Crear el archivo de variables de entorno

```bash
cp .env.example .env
```

Abrí el `.env` que se creó y asegurate que estas líneas estén así (para desarrollo local):

```env
DATABASE_URL=postgresql://agentia:agentia_dev@localhost:5432/agentia
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=cualquier-string-largo-para-desarrollo
```

Las otras variables (Anthropic, Meta, Stripe, etc.) las completás cuando las necesitás. Por ahora podés dejarlas vacías.

### 3. Levantar la base de datos y Redis con Docker

```bash
docker compose up db redis -d
```

Esto inicia dos contenedores en segundo plano:
- **agentia_db** → PostgreSQL en el puerto 5432
- **agentia_redis** → Redis en el puerto 6379

Verificá que estén corriendo:

```bash
docker compose ps
```

Deberías ver ambos con estado `running`.

### 4. Instalar dependencias de Python

```bash
pip install -r requirements.txt
```

> **Windows:** si falla `psycopg2-binary`, usá:
> ```bash
> pip install -r requirements.txt --only-binary=psycopg2-binary
> ```

### 5. Crear las tablas en la base de datos

Alembic lee los modelos del código y genera las tablas automáticamente:

```bash
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

> **Windows:** si `alembic` no se reconoce como comando, primero agregalo al PATH:
> ```powershell
> $env:PATH += ";$(python -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'Scripts'))")"
> ```

### 6. Levantar la API

```bash
uvicorn app.main:app --reload
```

La API queda disponible en `http://localhost:8000`

### 7. Verificar que todo funciona

Abrí en el navegador:
- `http://localhost:8000/health` → debe responder `{"status":"ok","db":"up","redis":"up"}`
- `http://localhost:8000/docs` → documentación interactiva de la API (solo en desarrollo)

---

## Levantar el proyecto (días siguientes)

Una vez que ya hiciste la configuración inicial, para trabajar solo necesitás:

```bash
# 1. Levantar Docker (si no está corriendo)
docker compose up db redis -d

# 2. Levantar la API
uvicorn app.main:app --reload
```

---

## Estructura del proyecto

```
agentia/
├── app/
│   ├── main.py                  # Punto de entrada de FastAPI
│   ├── core/
│   │   ├── config.py            # Variables de entorno y configuración
│   │   ├── models/              # Tablas de la base de datos (SQLAlchemy)
│   │   ├── schemas/             # Validación de datos de entrada/salida (Pydantic)
│   │   ├── services/            # Lógica de negocio reutilizable
│   │   ├── celery_app.py        # Configuración de tareas en segundo plano
│   │   ├── redis_client.py      # Conexión a Redis y manejo de conversaciones
│   │   └── tasks/
│   │       └── subscription_tasks.py  # Cron de suscripciones (avisos, suspensión)
│   ├── agents/
│   │   ├── barber_ai/           # Agente de WhatsApp para barberías
│   │   └── email_ai/            # Agente de resumen de correos (próximamente)
│   ├── api/
│   │   └── v1/
│   │       └── endpoints/
│   │           ├── health.py    # GET /health
│   │           └── webhook.py   # POST /webhook/wa (mensajes de WhatsApp)
│   └── db/
│       └── session.py           # Conexión a PostgreSQL
├── alembic/                     # Migraciones de base de datos
├── docker-compose.yml           # PostgreSQL + Redis en Docker
├── Dockerfile                   # Imagen Docker de la API
├── requirements.txt             # Dependencias de Python
└── .env.example                 # Plantilla de variables de entorno
```

---

## Glosario rápido

| Término | Explicación simple |
|---|---|
| **PostgreSQL** | Base de datos principal. Guarda barberías, servicios, suscripciones, etc. |
| **Redis** | Base de datos en memoria. Guarda el contexto de cada conversación de WhatsApp (30 min) y las colas de Celery. |
| **Celery** | Sistema de tareas programadas. Corre el cron diario que revisa suscripciones y manda avisos. |
| **Alembic** | Control de versiones de la base de datos. Cuando cambiás un modelo, genera el SQL para actualizar la DB sin perder datos. |
| **FastAPI** | Framework web. Maneja el webhook de WhatsApp, los endpoints del dashboard, etc. |
| **Docker** | Corre PostgreSQL y Redis en contenedores aislados. Cualquiera puede levantar el proyecto sin instalar nada extra. |
| **Tenant** | Cada barbería cliente de la plataforma. El sistema es multi-tenant: una sola instancia atiende a todas las barberías. |

---

## Variables de entorno

| Variable | Descripción | Cuándo la necesitás |
|---|---|---|
| `DATABASE_URL` | Conexión a PostgreSQL | Desde el día 1 |
| `REDIS_URL` | Conexión a Redis | Desde el día 1 |
| `SECRET_KEY` | Firma de tokens JWT | Desde el día 1 |
| `ANTHROPIC_API_KEY` | API de Claude (IA) | Al implementar el agente |
| `META_VERIFY_TOKEN` | Verificación del webhook de WhatsApp | Al conectar WhatsApp |
| `META_APP_SECRET` | Seguridad del webhook de Meta | Al conectar WhatsApp |
| `DIALOG360_API_KEY` | Envío de mensajes WhatsApp via 360dialog | Al conectar WhatsApp |
| `STRIPE_SECRET_KEY` | Cobros con tarjeta | Al implementar pagos |
| `STRIPE_WEBHOOK_SECRET` | Verificar eventos de Stripe | Al implementar pagos |

---

## Comandos útiles

```bash
# Ver logs de los contenedores Docker
docker compose logs -f

# Detener todo
docker compose down

# Crear una nueva migración después de cambiar un modelo
alembic revision --autogenerate -m "descripcion del cambio"
alembic upgrade head

# Revertir la última migración
alembic downgrade -1

# Ver el estado de las migraciones
alembic current
```

---

## Contacto

Proyecto desarrollado por Sebastian. Cualquier duda sobre la arquitectura o el negocio, consultá directamente.