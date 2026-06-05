import os
from flask import Flask
from flask_mysqldb import MySQL
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['MYSQL_HOST'] = os.getenv("MYSQL_HOST")
app.config['MYSQL_USER'] = os.getenv("MYSQL_USER")
app.config['MYSQL_PASSWORD'] = os.getenv("MYSQL_PASSWORD")
app.config['MYSQL_DB'] = os.getenv("MYSQL_DB")
app.config['MYSQL_PORT'] = int(os.getenv("MYSQL_PORT", 3306))

mysql = MySQL(app)

def fix():
    with app.app_context():
        cursor = mysql.connection.cursor()
        
        print("Buscando constraints en 'tramites'...")
        cursor.execute("SHOW CREATE TABLE tramites")
        create_sql = cursor.fetchone()[1]
        print(f"SQL actual: {create_sql}")
        
        # Intentar eliminar la constraint antigua si existe
        try:
            # En el log vimos 'tramites_ibfk_1'
            cursor.execute("ALTER TABLE tramites DROP FOREIGN KEY tramites_ibfk_1")
            print("Constraint 'tramites_ibfk_1' eliminada.")
        except Exception as e:
            print(f"No se pudo eliminar 'tramites_ibfk_1': {e}")

        try:
            cursor.execute("ALTER TABLE tramites DROP FOREIGN KEY tramites_ibfk_2")
            print("Constraint 'tramites_ibfk_2' eliminada.")
        except Exception as e:
            print(f"No se pudo eliminar 'tramites_ibfk_2': {e}")

        try:
            cursor.execute("ALTER TABLE tramites DROP FOREIGN KEY tramites_ibfk_3")
            print("Constraint 'tramites_ibfk_3' eliminada.")
        except Exception as e:
            print(f"No se pudo eliminar 'tramites_ibfk_3': {e}")

        try:
            # Agregar la correcta
            cursor.execute("ALTER TABLE tramites ADD CONSTRAINT fk_usuario_login FOREIGN KEY (usuario_id) REFERENCES usuarios_login(id)")
            print("Nueva constraint 'fk_usuario_login' agregada correctamente.")
        except Exception as e:
            print(f"La constraint 'fk_usuario_login' ya existe o no se pudo agregar: {e}")
            
        mysql.connection.commit()
        cursor.close()

if __name__ == "__main__":
    fix()
