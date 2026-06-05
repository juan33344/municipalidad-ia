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
    cursor.execute("SELECT email, password FROM usuarios_login")
    users = cursor.fetchall()
    for u in users:
        print(f"Email: {u[0]}, PW Start: {u[1][:20]}...")
    db.close()
except Exception as e:
    print(f"Error: {e}")
