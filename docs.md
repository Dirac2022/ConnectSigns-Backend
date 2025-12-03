
## `models.py`

Este archivo no ejecuta nada. Es un **mapa**. Define cómo se ven tus datos en la memoria de Python y en el disco duro (Base de Datos).

```python
from typing import Optional
from sqlmodel import Field, SQLModel
from datetime import date
```

  * **`Optional`**: Permite que una variable sea `None` (vacía).
  * **`SQLModel, Field`**: Las herramientas principales. `SQLModel` conecta Python con la Base de Datos.
  * **`date`**: Necesario para manejar fechas (Año-Mes-Día) sin horas.

<!-- end list -->

```python
# Tabla de Logros
class Achievement(SQLModel, table=True):
```

  * **`class ...`**: Define un objeto.
  * **`table=True`**: Esta es la instrucción clave. Le dice a Python: *"Oye, cuando crees la base de datos, quiero que crees una hoja de cálculo (Tabla) llamada 'achievement' con estas columnas"*.

<!-- end list -->

```python
    id: Optional[int] = Field(default=None, primary_key=True)
```

  * **`id`**: El DNI del dato.
  * **`primary_key=True`**: Garantiza que el número sea único.
  * **`default=None`**: Al crearlo en Python no tiene ID. La base de datos se lo asignará automáticamente (1, 2, 3...) al guardarlo.

<!-- end list -->

```python
    name: str = Field(index=True)
```

  * **`index=True`**: Crea un índice de búsqueda. Hace que buscar logros por nombre sea milisegundos más rápido.

<!-- end list -->

```python
    unlocked: bool = Field(default=False)
```

  * **Conexión Visual:** Este `True` o `False` es el que viaja a React.
      * Si es `True` -\> React aplica CSS: `bg-gradient-to-br from-yellow-50...`
      * Si es `False` -\> React aplica CSS: `bg-gray-100 opacity-60`.

<!-- end list -->

```python
class DailyProgress(SQLModel, table=True):
    """Guarda el puntaje obtenido en una fecha especifica"""
    id: Optional[int] = Field(default=None, primary_key=True)
    date_: date = Field(index=True)  # <--- OJO AQUÍ
    score: int = Field(default=0)
```

  * **`date_`**: Notarás el guion bajo. Esto se hace porque `date` es una palabra reservada en Python (el tipo de dato). Para no confundir al sistema, llamamos a la columna `date_`.
  * **`score`**: Aquí guardaremos la altura de la barra del gráfico.

-----

## `init_db.py`

Este script es **ejecutable**. Su único trabajo es nacer, crear la base de datos, plantar la información inicial y morir.

```python
from sqlmodel import SQLModel, Session, create_engine, select
# ... imports de tus modelos ...
```

```python
# Configuracion de la conexion
sqlite_file_name = "connect_signs.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
engine = create_engine(sqlite_url)
```

  * **`sqlite:///`**: Es el protocolo. Le dice al sistema "No busques un servidor en internet, busca un archivo en este disco duro".
  * **`engine`**: Es el "motor". Es el objeto que sabe hablar SQL.

<!-- end list -->

```python
def create_db_and_tables():
    SQLModel.metadata.create_all(engine)
```

  * **La Magia**: Esta línea lee tus clases de `models.py` y genera el archivo `.db` físico con las tablas vacías.

<!-- end list -->

```python
def seed_data():
    with Session(engine) as session:
```

  * **`with Session...`**: Abre una transacción. Imagina que abres una caja. Todo lo que hagas dentro de este bloque indentado está "en preparación". Cuando sales del bloque, la caja se cierra.

<!-- end list -->

```python
        existing_stats = session.exec(select(UserStats)).first()
        if not existing_stats:
             # ... creación de objetos ...
            today = date.today()
            
            # SIMULACIÓN DE TIEMPO
            progress_data = [
                DailyProgress(date_=today - timedelta(days=0), score=85), # Hoy
                DailyProgress(date_=today - timedelta(days=1), score=40), # Ayer
                # ...
            ]
```

  * **`timedelta(days=1)`**: Resta un día a la fecha de hoy.
  * **Lógica:** Aquí estás creando objetos en la memoria RAM de Python. Aún no están en la base de datos.

<!-- end list -->

```python
            for ach in achievements:
                session.add(ach) # <--- "Añadir a la caja"
            
            session.commit() # <--- "Guardar cambios"
```

  * **`session.add()`**: Pone el objeto en la cola de espera.
  * **`session.commit()`**: **El momento de la verdad.** Escribe físicamente en el archivo `connect_signs.db`. Si no pones esto, no se guarda nada.

-----

## (La API): `main.py`

Este es el programa que se queda **encendido** escuchando peticiones.

```python
# ... imports ...
app = FastAPI(...)
```

  * Inicializa el servidor.

<!-- end list -->

```python
# Configurar los permisos (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"...], 
    # ...
)
```

  * **El Portero de Discoteca:** Por seguridad, los navegadores bloquean conexiones entre puertos distintos (React está en el 5173, Python en el 8000).
  * **Lógica:** Este código le dice al navegador: "Tranquilo, conozco al chico del puerto 5173, déjalo pasar". Sin esto, tu React tiraría un error rojo en consola.

<!-- end list -->

```python
# Dependencia de sesion
def get_session():
    with Session(engine) as session:
        yield session
```

  * **Dependency Injection (`yield`)**: Concepto avanzado.
    1.  Cuando llega una petición (ej: React pide `/stats`), FastAPI ejecuta esto y abre la base de datos.
    2.  Entrega (`yield`) la sesión a la función de abajo.
    3.  La función usa la base de datos.
    4.  Cuando la función termina, FastAPI vuelve aquí y cierra la sesión automáticamente. Evita que la base de datos se sature de conexiones abiertas.

#### Endpoint: Progreso Semanal (Donde estaba la confusión)

```python
@app.get("/weekly-progress")
def get_weekly_progress(session: Session = Depends(get_session)):
    today = date.today()
    
    # MATEMÁTICA DE FECHAS
    # Si hoy es Lunes (0), restamos 0 dias -> Inicio = Hoy
    # Si hoy es Miércoles (2), restamos 2 dias -> Inicio = Lunes
    start_of_week = today - timedelta(days=today.weekday())
```

  * Define el "Lunes de esta semana".

<!-- end list -->

```python
    # SQL: "Dame todo lo que tenga fecha mayor o igual al Lunes"
    statement = select(DailyProgress).where(DailyProgress.date_ >= start_of_week)
    results = session.exec(statement).all()
```

  * Aquí recuperas solo los datos relevantes.

<!-- end list -->

```python
    # DICCIONARIO PARA BÚSQUEDA RÁPIDA
    # Transforma la lista de objetos en: { "2023-12-01": 85, "2023-11-30": 40 }
    progress_map = {record.date_: record.score for record in results}
```

```python
    # RELLENADO DE HUECOS (Zero-Filling)
    for i in range(7):
        current_day_date = start_of_week + timedelta(days=i)
        
        # Busca en el diccionario. Si no existe la fecha, devuelve 0.
        score = progress_map.get(current_day_date, 0)
        data_points.append(score)
```

  * **Conexión Visual:** Este array `data_points` (ej: `[85, 40, 0, 0...]`) es exactamente lo que tu componente React `ProgressDashboard` recibe en `weeklyData.data`.
  * React usa esos números para poner `style={{ height: '${height}%' }}`.

#### Endpoint: Actualizar Progreso (El Trigger)

```python
@app.post("/update-progress")
def update_progress(session: Session = Depends(get_session)):
    # ...
    # Lógica de "Find or Create" (Busca o Crea)
    stats = session.exec(select(UserStats)).first()
    if not stats:
        stats = UserStats(...) # Crea si no existe
        session.add(stats)
    
    stats.signs_mastered += 1 # Suma 1
    # ...
    session.commit() # Guarda
```

  * Este es el endpoint que llamará tu compañero desde `PracticeMode`. Es el único que **modifica** la base de datos (`POST`). Los demás solo leen (`GET`).

-----

### Resumen de la Arquitectura

1.  **`models.py`**: Define las reglas del juego (tipos de datos).
2.  **`init_db.py`**: Prepara el terreno (crea el archivo `.db` y datos falsos).
3.  **`main.py`**: Es el trabajador que atiende a los clientes (React).
4.  **Flujo:** React pide datos -\> `main.py` consulta `.db` usando las reglas de `models.py` -\> `main.py` responde JSON -\> React usa ese JSON para pintar CSS y alturas.
