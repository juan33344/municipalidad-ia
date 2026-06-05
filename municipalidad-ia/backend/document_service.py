import fitz  # PyMuPDF
import os
import re
from PIL import Image
import pytesseract

# Configuración de Tesseract
# Si Tesseract no está en el PATH, se puede especificar la ruta aquí:
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Palabras clave para urgencia
URGENCY_KEYWORDS = [
    "urgente", "emergencia", "peligro", "riesgo", "inmediato", 
    "colapso", "grave", "crítico", "daño", "afectado",
    "niños", "ancianos", "discapacidad", "salud", "vida"
]

def extract_text_from_pdf(file_path):
    """Extrae el texto de un archivo PDF."""
    text = ""
    try:
        doc = fitz.open(file_path)
        for page in doc:
            text += page.get_text()
        doc.close()
    except Exception as e:
        print(f"Error al extraer texto de PDF: {e}")
    return text

def extract_text_from_image(file_path):
    """Extrae texto de una imagen usando OCR (Tesseract)."""
    try:
        text = pytesseract.image_to_string(Image.open(file_path), lang='spa')
        return text
    except Exception as e:
        print(f"Error al extraer texto de imagen (OCR): {e}. Asegúrese de tener Tesseract instalado.")
        return ""

def extract_text(file_path):
    """Extrae texto dependiendo de la extensión del archivo."""
    ext = file_path.lower().split('.')[-1]
    if ext == 'pdf':
        return extract_text_from_pdf(file_path)
    elif ext in ['png', 'jpg', 'jpeg', 'bmp', 'tiff']:
        return extract_text_from_image(file_path)
    return ""

def analyze_document_urgency(file_path):
    """Analiza el contenido del documento para determinar un puntaje de urgencia (0-100)."""
    text = extract_text(file_path).lower()
    
    if not text:
        return {"score": 0, "keywords_found": [], "text_preview": ""}

    # Contar ocurrencias de palabras clave
    score = 0
    matches = []
    for word in URGENCY_KEYWORDS:
        count = len(re.findall(r'\b' + re.escape(word) + r'\b', text))
        if count > 0:
            score += count * 10
            matches.append(word)
    
    # Normalizar score a un máximo de 100
    final_score = min(100, score)
    
    return {
        "score": final_score,
        "keywords_found": list(set(matches)), # Unicidad
        "text_preview": text[:200] + "..." if len(text) > 200 else text
    }

def validate_document_type(file_path, expected_type):
    """Valida si el documento parece coincidir con el tipo de trámite seleccionado."""
    text = extract_text(file_path).lower()
    
    if not text:
        return True, [] # Si no hay texto (ej: imagen borrosa), no bloqueamos pero no validamos

    # Mapeo simple de trámites a palabras clave esperadas
    type_keywords = {
        "Licencia de Funcionamiento": ["negocio", "local", "comercio", "establecimiento", "ruc"],
        "Partida de Nacimiento": ["nacimiento", "reniec", "madre", "padre", "hijo", "inscripción"],
        "Pago de Arbitrios": ["arbitrios", "predial", "tributo", "pago", "municipalidad"],
        "Construcción": ["obra", "edificación", "plano", "licencia", "construcción", "ingeniero"],
    }
    
    if expected_type in type_keywords:
        keywords = type_keywords[expected_type]
        found = [word for word in keywords if word in text]
        # Si encuentra al menos una palabra clave, es válido
        is_valid = len(found) > 0
        return is_valid, found
    
    return True, []
