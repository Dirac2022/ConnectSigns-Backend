from typing import Optional
from sqlmodel import Field, SQLModel
from datetime import date

# Tabla de Logros
class Achievement(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    icon: str
    unlocked: bool = Field(default=False)
    

# Tabla de estadisticas globales
# Aunque sea para una sola persona, necesitamos una tabla para
# guardar los contadores globales. Solo existirá una fila en esta tabla
class UserStats(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    signs_mastered: int = Field(default=0)
    streak_days: int = Field(default=0)
    
class DailyProgress(SQLModel, table=True):
    """Guarda el puntaje obtenido en una fecha especifica"""
    id: Optional[int] = Field(default=None, primary_key=True)
    date_: date = Field(index=True) # Para con confundir con la palabra reservada 'date' de Python
    score: int = Field(default=0)