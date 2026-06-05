import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import joblib

# =========================
# 1. CARGAR DATASET
# =========================
df = pd.read_csv("tramites.csv")

# =========================
# 2. LIMPIEZA DE DATOS
# =========================
df = df.dropna()

# =========================
# 3. CONVERTIR TEXTO A NÚMEROS
# =========================
le = LabelEncoder()
df["tipo_tramite"] = le.fit_transform(df["tipo_tramite"])

# =========================
# 4. VARIABLES
# =========================
X = df[["tipo_tramite", "tiempo_estimado"]]
y = df["prioridad_id"]

# =========================
# 5. DIVIDIR DATOS
# =========================
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# =========================
# 6. ENTRENAR MODELO
# =========================
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# =========================
# 7. GUARDAR MODELO
# =========================
joblib.dump(model, "modelo_prioridad.pkl")

print("✅ MODELO ENTRENADO CORRECTAMENTE")