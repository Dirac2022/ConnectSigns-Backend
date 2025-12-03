from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select, create_engine
from typing import List
from datetime import date, timedelta
import json
import numpy as np
import tensorflow as tf
import os
from dotenv import load_dotenv
from groq import Groq

from models import Achievement, UserStats, DailyProgress

from schemas import SignSequence, SignFrame, TextRefinementRequest

# Cargar variables de entorno
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL_GROQ = "llama-3.1-8b-instant"

groq_client = None
if GROQ_API_KEY:
    groq_client = Groq(api_key=GROQ_API_KEY)
else:
    print("⚠️ ADVERTENCIA: No se encontró GROQ_API_KEY en el archivo .env")
    


# Configuracion y constantes del modelo
MODEL_PATH = "modelo_senas.keras"
LABELS_PATH = "labels.json"
NUM_FRAMES = 30
CONFIDENCE_THRESHOLD = 0.50

# Variables globales del modelo AI
ai_model = None
labels_map = []

# ====================================================================================
# FUNCIONES HELPER (Logica de prueba.py adaptada)
# ====================================================================================

def extract_keypoints_from_frame(frame: SignFrame) -> np.ndarray:
    """
    Convierte un frame Pydantic a un array plano de Numpy
    Replica la logica de 'extract_keypoints' de prueba.py
    Garantiza que SIEMPRE devuelva 135 valores (9 + 63 + 63)
    """
    out = []
    
    # 1. Pose (prueba.py extrae indices especificos: 11, 12, 0)
    # pose_map = {"left_shoulder": 11, "right_shoulder": 12, "nose": 0}
    # El orden de insercion en el dict importa: 11, luego 12, luego 0.
    target_pose_indices = [11, 12, 0]
    
    # Verificamos si existe la pose Y si tiene suficientes puntos (Mediapipe suele dar 33)
    if frame.pose and len(frame.pose) >= 33:
        for idx in target_pose_indices:
            lm = frame.pose[idx]
            out.extend([lm.x, lm.y, lm.z])
    else:
        # Si no hay pose o esta incompleta, rellenamos con 9 ceros
        out.extend([0.0] * 9)
        
    # Mano izquierda (21 puntos * 3 coords = 63 valores)
    # Verificamos si existe y si tiene exactamente 21 puntos
    if frame.leftHand and len(frame.leftHand) == 21:
        for lm in frame.leftHand:
            out.extend([lm.x, lm.y, lm.z])
    else:
        # Si es None, o es una lista vacía [], o incompleta -> Rellenar con ceros
        out.extend([0.0] * 63)
        
    # Mano derecha (21 puntos * 3 coords = 63 valores)
    if frame.rightHand and len(frame.rightHand) == 21:
        for lm in frame.rightHand:
            out.extend([lm.x, lm.y, lm.z])
    else:
        out.extend([0.0] * 63)
        
    # Debug: Verificar longitud antes de devolver
    result = np.array(out, dtype=np.float32)
    if len(result) != 135:
        print(f"⚠️ Alerta: Frame corrupto generado con longitud {len(result)}. Se forzará a ceros.")
        return np.zeros(135, dtype=np.float32)
    
    return result


def fix_sequence(seq: np.ndarray) -> np.ndarray:
    """
    Ajusta la secuencia para que tenga exactamente 30 frames
    Copiado logicamente de prueba.py
    """
    if len(seq) >= NUM_FRAMES:
        idxs = np.linspace(0, len(seq)-1, NUM_FRAMES).astype(int)
        return seq[idxs]
    
    # Si faltan frames, repetimos el ultimo (padding)
    last = seq[-1]
    # Convertimos a lista para facilitar el append si es necesario, o usamos vstack
    seq_res = seq
    while len(seq_res) < NUM_FRAMES:
        seq_res = np.vstack([seq_res, last])
        
    return seq_res[:NUM_FRAMES]

# ====================================================================================
# CONFIGURACION DE LA BASE DE DATOS
# ====================================================================================
sqlite_file_name = "connect_signs.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

# Motor de conexion
# Necesario en SQLite para evitar errores con los hilos de FastAPI
connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)

# ====================================================================================
# CICLO DE VIDA
# ====================================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    global ai_model, labels_map
    print("---- CARGANDO MODELO DE IA Y LABELS ----")
    try:
        # Cargar modelo Keras
        ai_model = tf.keras.models.load_model(MODEL_PATH)
        print("Modelo .keras cargado")
        
        # Cargar labels JSON
        with open(LABELS_PATH, 'r') as f:
            labels_map = json.load(f)
        print(f"Labels cargados: {len(labels_map)} etiquetas.")
    except Exception as e:
        print(f"---- ERROR CRITICO CARGANDO IA: {e} ----")
        print("Verifica que 'modelo_senas.keras' y 'labels.json' esten en la carpeta.")
        
    yield
    
    print("---- LIBERANDO RECURSOS ----")
    ai_model = None


# ====================================================================================
# APP INIT
# ====================================================================================
app = FastAPI(
    title="Connect Signs API",
    description="Backend con Modelo Keras Integrado",
    version="1.0.0",
    lifespan=lifespan
)

        
# Configurar los permisos (CORS)
# Para que React se conecte sin errores
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"], # Puertos comunes de React
    allow_credentials=True,
    allow_methods=["*"], # Permite GET, POST, etc
    allow_headers=["*"],
)

# Dependencia de sesion
def get_session():
    with Session(engine) as session:
        yield session
        
      
# ====================================================================
# ENDPOINTS
# ====================================================================

# ------------------------------------------------------------------
# MODELO RECONOCIMIENTO DE SEÑAS
# ------------------------------------------------------------------

@app.post("/predict-sign")
async def predict_sign(sequence: SignSequence):
    """
    Recibe la secuencia de landmarks del fronted y devuelve la palabra predicha.
    """
    # Validar estado del modelo
    if ai_model is None or not labels_map:
        raise HTTPException(status_code=503, detail="El modelo no esta cargado en el servidor")
    
    try:
        frames_list = sequence.frames
        # Validacion basica de entrada
        if not frames_list:
            return {"prediction": None, "confidence": 0.0, "message": "No frames received"}
        
        print(f"Procesando secuencia de {len(frames_list)} frames...")
        
        # Procesamiento (Landmarks -> Array plano)
        processed_frames = []
        for frame in frames_list:
            # Esto convierte el objeto Pydantic en el array [x, y, z, ...] que espera el modelo
            kps = extract_keypoints_from_frame(frame)
            processed_frames.append(kps)
            
        # Convertir a numpy
        np_sequence = np.array(processed_frames) # Shape: (N, 135)
        
        # Ajustar la secuencia (Padding/Cutting a 30 frames)
        final_sequence = fix_sequence(np_sequence)
        
        # Expandir dimensiones (Batch size = 1)
        # El modelo espera (1, 30, 135)
        input_data = np.expand_dims(final_sequence, axis=0)
        
        # Prediccion
        predictions = ai_model.predict(input_data, verbose=1)[0]
        
        # ==============================================================
        # 🛠️ DEBUG: MOSTRAR PROBABILIDADES POR PALABRA
        # ==============================================================
        # 1. Unimos cada label con su probabilidad usando zip()
        # 2. Convertimos a float nativo de Python para que JSON no falle
        probs_dict = {label: float(prob) for label, prob in zip(labels_map, predictions)}
        
        # 3. Ordenamos de mayor a menor probabilidad (reverse=True)
        #    Así ves rápidamente cuál ganó y cuáles fueron las "segundas opciones"
        sorted_probs = dict(sorted(probs_dict.items(), key=lambda item: item[1], reverse=True))
        
        # 4. Imprimimos bonito usando json.dumps
        import json
        print("\n🔍 Probabilidades Detalladas:")
        # indent=2 hace que se vea escalonado y legible
        print(json.dumps(sorted_probs, indent=2)) 
        print("-" * 40)
        # ==============================================================
        
        # Post-procesamiento
        max_idx = int(np.argmax(predictions))
        confidence = float(predictions[max_idx])
        
        predicted_word = labels_map[max_idx]
        
        print(f"Prediccion: '{predicted_word}' ({confidence:.2f})")
        
        # Filtro de confianza
        if confidence >= CONFIDENCE_THRESHOLD:
            return {
                "prediction": predicted_word,
                "confidence": confidence
            }
        else:
            return {
                "prediction": None,
                "confidence": confidence,
                "message": "Low confidence"
            }
    except Exception as e:
        print(f"Error en inferencia: {e}")
        # Imprimir el stack trace para ver que falló
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error interno del modelo: {str(e)}")
    


# ------------------------------------------------------------------
# REFINAMIENTO DE TEXTO (GROQ REAL)
# ------------------------------------------------------------------
@app.post("/refine-text")
async def refine_text(request: TextRefinementRequest):
    """
    Recibe una lista de palabras y devuelve una frase natural
    """
    try:
        raw_words = request.words
        print(f"Solicitud de refinamiento recibida: {raw_words}")
        
        if not raw_words:
            return {"natural_text": ""}
        
        # Verificar si Groq esta configurado
        if not groq_client:
            raise HTTPException(status_code=503, detail="API KEY de Groq no configurada.")
        
        # Construir el prompt
        # Convertimos la lista ["yo", "querer", "comer"] a string "yo querer comer"
        raw_sentence = " ".join(raw_words) 
        
        system_prompt = (
            "Eres un asistente experto en interpretar Lengua de Señas. "
            "Tu tarea es recibir una secuencia de glosas (palabras sueltas) y convertirlas "
            "en una oración natural, coherente y gramaticalmente correcta en español. "
            "IMPORTANTE: Devuelve SOLO la oración corregida, sin explicaciones ni comillas."
            "Ejemplos:"
            "Recibes 'yo querer comer', devuelves 'Yo quiero comer"
            "Recibes 'yo ir baño', devuelves 'Iré al baño'"
        )
        
        user_prompt = f"Glosas: {raw_sentence}"
        print(f"Enviando a Groq...")
        
        # Llamada a la API de Groq
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            model=MODEL_GROQ,
            temperature=0.5,
            max_tokens=50,
        )
        
        # Obtener respuesta
        natural_text = chat_completion.choices[0].message.content.strip()
        print(f"Respuesta Groq: '{natural_text}'")
        return {"natural_text": natural_text}
    
    except Exception as e:
        print(f"Error en refinamiento con Groq: {e}")
        # Si falla la IA, devolvemos la frase cruda para no romper la UI 
        # Unido con un guión para saber que falló
        fallback_text = "-".join(request.words)
        return {"natural_text": fallback_text}

# ------------------------------------------------------------------
# DASHBOARDS
# ------------------------------------------------------------------
# Obtener logros (GET /achievements)
# Devuelve lista de logros
@app.get("/achievements", response_model=List[Achievement])
def read_achievements(session: Session = Depends(get_session)):
    """
    Consulta la base de datos y devuelve todos los logros guardados
    """
    logros = session.exec(select(Achievement)).all()
    return logros


# Obtener estadisticas de usuario (GET /stats)
@app.get("/stats", response_model=UserStats)
def read_user_stats(session: Session = Depends(get_session)):
    """
    Devuelve las estadisticas (señas dominadas, racha) del usuario
    """
    # Se busca el primer registro (al ser single-player, solo habrá uno)
    stats = session.exec(select(UserStats)).first()
    return stats


# Progreso semanal (GET /weekly-progress)
@app.get("/weekly-progress")
def get_weekly_progress(session: Session = Depends(get_session)):
    """Calcula el progreso de la seman actual (Lunes a Domingo)"""
    today = date.today()
    
    # Lunes
    start_of_week = today - timedelta(days=today.weekday())
    
    # Buscar los registros de progreso de semana actual
    statement = select(DailyProgress).where(DailyProgress.date_ >= start_of_week)
    results = session.exec(statement).all()
    
    # Convertir lista de BD a un diccionario
    progress_map = {record.date_: record.score for record in results}
    
    # Arrays para el fronted
    data_points = []
    labels = ['L', 'M', 'X', 'J', 'V', 'S', 'D']
    
    for i in range(7):
        current_day_date = start_of_week + timedelta(days=i)
        score = progress_map.get(current_day_date, 0)
        data_points.append(score)
        
    return {
        'labels': labels,
        'data':  data_points
    }
    
    
    
# Registra progreso
@app.post("/update-progress")
def update_progress(session: Session = Depends(get_session)):
    """
    Incrementa en 1 las señas dominadas y suma puntos al dia de hoy.
    Se llama cada vez que el usuario acierta una seña en el Fronted
    """
    try:
        # Actualizar Stats globales
        stats = session.exec(select(UserStats)).first()
        if not stats:
            stats = UserStats(signs_mastered=0, streak_days=0)
            session.add(stats)
            
        # Incrementeamos el contador de señas dominadas
        stats.signs_mastered += 1
        session.add(stats)
        
        # Actualizar progreso diario
        today = date.today()
        daily = session.exec(select(DailyProgress).where(DailyProgress.date_ == today)).first()
        
        if not daily:
            # Si es la primera vez que juega hoy, creamos el registro
            daily = DailyProgress(date_=today, score=0)
            
        daily.score += 10
        session.add(daily)
        
        # Guardar cambios
        session.commit()
        
        return {"status": "success", "new_score": daily.score, "total_mastered": stats.signs_mastered}
    
    except Exception as e:
        print(f"Error actualizando progreso: {e}")
        raise HTTPException(status_code=500, detail="Error guardando el progreso")
    