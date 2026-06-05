import os
import joblib
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split

MODEL_PRIORITY_FILE = "modelo_prioridad.pkl"
MODEL_TIME_FILE = "modelo_tiempo.pkl"
DATA_FILE = "tramites.csv"

PRIORITY_LABELS = {
    1: "Alta",
    2: "Media",
    3: "Baja"
}

def train_models():
    """Entrena y valida los modelos de ML según el caso práctico."""
    if not os.path.exists(DATA_FILE):
        raise FileNotFoundError(f"Dataset no encontrado: {DATA_FILE}")

    df = pd.read_csv(DATA_FILE)
    df = df.dropna()

    # Features: Tipo, Tiempo Estimado (Manual), Complejidad (1-5), Historial (trámites previos)
    features = ["tipo_tramite", "tiempo_estimado", "complejidad", "historial_usuario"]
    X = df[features]
    y_priority = df["prioridad_id"].astype(int)
    y_time = df["dias_reales"].astype(float)

    # Preprocesamiento: OneHot para texto, StandardScaler para números
    transformer = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["tipo_tramite"]),
            ("num", StandardScaler(), ["tiempo_estimado", "complejidad", "historial_usuario"])
        ],
        remainder="passthrough",
    )

    # 1. MODELO DE PRIORIDAD (Reducción de errores en procesamiento)
    X_train, X_test, y_train, y_test = train_test_split(X, y_priority, test_size=0.2, random_state=42)
    model_priority = Pipeline([
        ("transformer", transformer),
        ("classifier", RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42))
    ])
    model_priority.fit(X_train, y_train)
    acc = model_priority.score(X_test, y_test)
    print(f"[*] Modelo Prioridad entrenado. Precisión (Accuracy): {acc:.4f}")
    joblib.dump(model_priority, MODEL_PRIORITY_FILE)

    # 2. MODELO DE TIEMPO (Optimización de tiempos de espera)
    X_train, X_test, y_train, y_test = train_test_split(X, y_time, test_size=0.2, random_state=42)
    model_time = Pipeline([
        ("transformer", transformer),
        ("regressor", RandomForestRegressor(n_estimators=200, random_state=42))
    ])
    model_time.fit(X_train, y_train)
    r2 = model_time.score(X_test, y_test)
    print(f"[*] Modelo Tiempo entrenado. R2 Score: {r2:.4f}")
    joblib.dump(model_time, MODEL_TIME_FILE)

    return model_priority, model_time

def load_models():
    if os.path.exists(MODEL_PRIORITY_FILE) and os.path.exists(MODEL_TIME_FILE):
        try:
            return joblib.load(MODEL_PRIORITY_FILE), joblib.load(MODEL_TIME_FILE)
        except:
            return train_models()
    return train_models()

# Singleton para los modelos
MODEL_PRIORITY, MODEL_TIME = load_models()

def predict_priority(tipo_tramite: str, tiempo_estimado: int, historial_usuario: int = 0) -> int:
    # Estimamos complejidad base según el tipo si no se provee
    complejidad = 3 
    if "Construcción" in tipo_tramite or "ITSE" in tipo_tramite:
        complejidad = 5
    elif "Civil" in tipo_tramite or "Arbitrios" in tipo_tramite:
        complejidad = 1

    input_df = pd.DataFrame([{
        "tipo_tramite": tipo_tramite,
        "tiempo_estimado": int(tiempo_estimado),
        "complejidad": complejidad,
        "historial_usuario": int(historial_usuario)
    }])
    prediction = MODEL_PRIORITY.predict(input_df)
    return int(prediction[0])

def predict_completion_days(tipo_tramite: str, tiempo_estimado: int, historial_usuario: int = 0) -> float:
    complejidad = 3
    if "Construcción" in tipo_tramite or "ITSE" in tipo_tramite:
        complejidad = 5
    elif "Civil" in tipo_tramite or "Arbitrios" in tipo_tramite:
        complejidad = 1

    input_df = pd.DataFrame([{
        "tipo_tramite": tipo_tramite,
        "tiempo_estimado": int(tiempo_estimado),
        "complejidad": complejidad,
        "historial_usuario": int(historial_usuario)
    }])
    prediction = MODEL_TIME.predict(input_df)
    return round(float(prediction[0]), 1)

def priority_label(value: int) -> str:
    return PRIORITY_LABELS.get(int(value), "Media")

def risk_score(tipo_tramite: str, tiempo_estimado: int, historial_usuario: int = 0, prioridad: int | None = None) -> int:
    if prioridad is None:
        prioridad = predict_priority(tipo_tramite, tiempo_estimado, historial_usuario)

    pred_days = predict_completion_days(tipo_tramite, tiempo_estimado, historial_usuario)
    
    # Riesgo basado en desviación de la promesa manual vs predicción IA
    if tiempo_estimado <= 0: return 100
    
    diff = pred_days - tiempo_estimado
    if diff > 0:
        # Si la IA predice más días de lo prometido, el riesgo sube rápido
        base_risk = 50 + (diff / tiempo_estimado) * 50
    else:
        # Si la IA predice igual o menos, el riesgo es bajo pero no cero
        base_risk = 20 + (pred_days / tiempo_estimado) * 10
        
    if prioridad == 1: # Alta prioridad = Mayor presión, mayor riesgo percibido
        base_risk += 15
        
    return int(max(0, min(100, base_risk)))
