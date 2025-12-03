from pydantic import BaseModel
from typing import List, Optional

class Landmark (BaseModel):
    x: float
    y: float
    z: float
    visibility: Optional[float] = None
    
    
class SignFrame(BaseModel):
    timestamp: float
    pose: Optional[List[Landmark]] = None
    leftHand: Optional[List[Landmark]] = None
    rightHand: Optional[List[Landmark]] = None
    
    
class SignSequence(BaseModel):
    """
    Este es el 'paquete que envía el fronted:
    Una lista de frames capturados durante 2 o 3 segundos
    """
    frames: List[SignFrame]
    
    
class TextRefinementRequest(BaseModel):
    words: List[str] # Ejemplo ["yo", "querer", "comer"]