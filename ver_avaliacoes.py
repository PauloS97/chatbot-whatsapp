import sqlite3
import sys

conexao = sqlite3.connect("clientes.db")
cursor = conexao.cursor()

try:
    if len(sys.argv) > 1 and sys.argv[1] == "limpar":
        cursor.execute("DELETE FROM avaliacoes")
        conexao.commit()
        print("Tabela avaliacoes esvaziada.")
        sys.exit()

    print("\nTODAS AS AVALIACOES")
    print("id | momento | pedida em | nota | respondida em")
    linhas = cursor.execute(
        "SELECT id, momento, solicitada_em, nota, respondida_em FROM avaliacoes ORDER BY id"
    ).fetchall()
    if not linhas:
        print("(nenhuma avaliacao registrada ainda)")
    for linha in linhas:
        print(" | ".join("-" if v is None else str(v) for v in linha))

    print("\nRESUMO POR MOMENTO")
    print("momento | pedidas | respondidas | media")
    for linha in cursor.execute(
        "SELECT momento, COUNT(*), COUNT(nota), ROUND(AVG(nota), 2) FROM avaliacoes GROUP BY momento"
    ):
        print(" | ".join("-" if v is None else str(v) for v in linha))

    print("\nTOTAL GERAL")
    print("pedidas | respondidas | media")
    for linha in cursor.execute("SELECT COUNT(*), COUNT(nota), ROUND(AVG(nota), 2) FROM avaliacoes"):
        print(" | ".join("-" if v is None else str(v) for v in linha))

    print("\nDISTRIBUICAO DAS NOTAS")
    print("nota | quantidade")
    for linha in cursor.execute(
        "SELECT nota, COUNT(*) FROM avaliacoes WHERE nota IS NOT NULL GROUP BY nota ORDER BY nota DESC"
    ):
        print(" | ".join(str(v) for v in linha))
except sqlite3.OperationalError:
    print("A tabela avaliacoes nao existe. Rode o app.py uma vez antes.")
finally:
    conexao.close()