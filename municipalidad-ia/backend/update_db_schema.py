import os
import MySQLdb
from dotenv import load_dotenv

load_dotenv()

def update_schema():
    try:
        conn = MySQLdb.connect(
            host=os.getenv("MYSQL_HOST"),
            user=os.getenv("MYSQL_USER"),
            passwd=os.getenv("MYSQL_PASSWORD"),
            db=os.getenv("MYSQL_DB"),
            port=int(os.getenv("MYSQL_PORT", 3306))
        )
        cursor = conn.cursor()
        
        print("Agregando columnas doc_urgency_score y doc_validation_json...")
        
        try:
            cursor.execute("ALTER TABLE tramites ADD COLUMN doc_urgency_score INT DEFAULT 0")
            print("Columna doc_urgency_score agregada.")
        except Exception as e:
            print(f"doc_urgency_score ya existe o error: {e}")

        try:
            cursor.execute("ALTER TABLE tramites ADD COLUMN doc_validation_json TEXT")
            print("Columna doc_validation_json agregada.")
        except Exception as e:
            print(f"doc_validation_json ya existe o error: {e}")
            
        conn.commit()
        cursor.close()
        conn.close()
        print("Esquema actualizado correctamente.")
        
    except Exception as e:
        print(f"Error conectando a la base de datos: {e}")

if __name__ == "__main__":
    update_schema()
