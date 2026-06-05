import MySQLdb
import os
from dotenv import load_dotenv

load_dotenv()

try:
    db = MySQLdb.connect(
        host=os.getenv("MYSQL_HOST"),
        user=os.getenv("MYSQL_USER"),
        passwd=os.getenv("MYSQL_PASSWORD"),
        db=os.getenv("MYSQL_DB"),
        port=int(os.getenv("MYSQL_PORT", 3306))
    )
    cursor = db.cursor()
    cursor.execute("SELECT id, nombre, email, rol FROM usuarios_login")
    users = cursor.fetchall()
    print(f"Total usuarios encontrados: {len(users)}")
    for u in users:
        print(u)
    db.close()
except Exception as e:
    print(f"Error conectando a la DB: {e}")
