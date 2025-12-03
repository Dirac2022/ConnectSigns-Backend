# ConnectSigns - Backend & Dashboard

Este repositorio contiene el backend (API) y la lógica de base de datos para la aplicación de aprendizaje de lenguaje de señas **ConnectSigns**, así como las instrucciones de integración con el Frontend.

## Requisitos Previos

Antes de iniciar, asegúrate de tener instalado:

* **Python 3.11+** (Asegúrate de marcar "Add to PATH" al instalar).
* **Node.js & npm** (Para ejecutar el Frontend).
* **VSCode** (Recomendado).

## Inicio rápido para Windows

```bash
# Windows (usando Python Launcher para asegurar versión 3.11)
py -3.11 -m venv .venv
# Windows (usando Python Launcher para asegurar versión 3.11)
py -3.11 -m venv .venv
# Instalar dependencias
pip install -r requirements.txt
# Si no carga el backend probar cambiando el puerto. (Ver instrucciones mas abajo)
uvicorn main:app --reload
```


## Instrucciones de Instalación (Backend)

Sigue estos pasos para levantar el servidor API.

### 1. Configurar el Entorno Virtual
Abre una terminal en la carpeta `connect-signs-backend`:

```bash
# Windows (usando Python Launcher para asegurar versión 3.11)
py -3.11 -m venv .venv

# Activar el entorno
.venv\Scripts\activate
````

### 2\. Instalar Dependencias


```bash
pip install -r requirements.txt
```

### 3\. Inicializar la Base de Datos

Ejecuta el script para crear el archivo `.db` y cargar los datos iniciales (Logros, Estadísticas):

```bash
python init_db.py
```

*Deberías ver el mensaje: "Datos guardados exitosamente\!" y aparecerá un archivo `connect_signs.db`.*

### 4\. Ejecutar el Servidor

Levanta la API de FastAPI:

```bash
uvicorn main:app --reload
```

El servidor estará corriendo en: `http://localhost:8000`
Puedes cambiar el numero de puerto con `uvicorn main:app --reload --port <numero_puerto>`


## Estructura del Proyecto (Backend)

```text

```

## Endpoints de la API

Puedes probar la API directamente entrando a: `http://localhost:8000/docs`

| Método | Ruta              | Descripción |
|--------|-------------------|-------------|
| `POST` | `/predict-sign`   | Recibe una secuencia de landmarks desde el frontend y devuelve la seña/palabra predicha por el modelo de IA. También retorna el nivel de confianza. |
| `POST` | `/refine-text`    | Toma una lista de palabras (glosas) y genera una oración natural en español usando Groq. |
| `GET`  | `/achievements`   | Lista todos los logros almacenados en la base de datos (con su estado). |
| `GET`  | `/stats`          | Obtiene las estadísticas globales del usuario (señas dominadas, racha, etc.). |
| `GET`  | `/weekly-progress`| Devuelve los datos de progreso de los últimos 7 días, pensados para el gráfico semanal. |
| `POST` | `/update-progress`| Se llama cada vez que el usuario acierta una seña. Incrementa señas dominadas y suma puntos al progreso diario. |


## Solución de Problemas Comunes

**1. Error de CORS en el navegador**

  * Asegúrate de que en `main.py`, la sección `allow_origins` incluya el puerto donde corre tu React (usualmente 5173 o 3000).

**2. "AttributeError: type object 'DailyProgress' has no attribute 'date'"**

  * Revisa `models.py`. Si definiste el campo como `date_` (con guion bajo), debes usar `.date_` en todas tus consultas en `main.py`.

**3. La base de datos no se actualiza**

  * Si cambiaste algo en `models.py` (agregaste una columna), borra el archivo `connect_signs.db` y vuelve a ejecutar `python init_db.py` para regenerarlo.
