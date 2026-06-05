import requests
import pandas as pd

url = "http://127.0.0.1:5000/dataset_tramites"

data = requests.get(url).json()

df = pd.DataFrame(
    data,
    columns=["tipo_tramite", "tiempo_estimado", "prioridad_id"]
)

df.to_csv("tramites.csv", index=False)

print("✅ CSV generado correctamente")