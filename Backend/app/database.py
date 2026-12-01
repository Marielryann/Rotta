import os
import pymysql
from dotenv import load_dotenv

load_dotenv()


def conectar():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "rotta_dba"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def buscar_todos(sql, parametros=()):
    conexao = conectar()
    try:
        with conexao.cursor() as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchall()
    finally:
        conexao.close()
