from sqlmodel import SQLModel, Session, create_engine, select
from models import Achievement, UserStats, DailyProgress
from datetime import date, timedelta
import random


# Configuracion de la conexion
sqlite_file_name = "connect_signs.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(sqlite_url)

def create_db_and_tables():
    """Crea las tablas basandose en los modelos de models.py"""
    SQLModel.metadata.create_all(engine)
    

def seed_data():
    """Llena la base de datos con informacion inicial"""
    with Session(engine) as session:
        # Verificamos si ya existen stats para no duplicar
        existing_stats = session.exec(select(UserStats)).first()
        
        if not existing_stats:
            print("--- Creando datos iniciales ---")
            
            # Logros
            achievements = [
                Achievement(name='Maestro del saludo', icon='👋', unlocked=True),
                Achievement(name='Experto en Preguntas', icon='❓', unlocked=True),
                Achievement(name='Conversador', icon='💬', unlocked=False),
                Achievement(name='Poliglota de Señas', icon='🌍', unlocked=False),
            ]
            
            stats = UserStats(signs_mastered=6, streak_days=4)
            
            # Simula progreso semanal
            today = date.today()
            
            progress_data = [
                DailyProgress(date_=today - timedelta(days=0), score=85),
                DailyProgress(date_=today - timedelta(days=1), score=40),
                DailyProgress(date_=today - timedelta(days=3), score=90),
                DailyProgress(date_=today - timedelta(days=4), score=60)
            ]
            
            # Agrega a todo a la sesion
            for ach in achievements:
                session.add(ach)
            
            for prog in progress_data:
                session.add(prog)
                
            session.add(stats)
            
            # Guarda cambios
            session.commit()
            print("Datos guardados exitosamente!")
            
        else:
            print("La base de datos ya tiene informacion. No se hicieron cambios")     
            

if __name__ == '__main__':
    create_db_and_tables()
    seed_data()       