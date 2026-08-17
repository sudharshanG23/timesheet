import psycopg2
try:
    conn = psycopg2.connect(
        host="127.0.0.1",
        port=5432,
        dbname="lightidea_1",
        user="lightidea_1",
        password="lightidea321"
    )
    print("Connection successful!")
    conn.close()
except Exception as e:
    print("Connection failed:", e)
