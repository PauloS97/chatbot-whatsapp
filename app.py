import os
import sqlite3
import requests
import time
import logging
import hashlib
import hmac
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from google.cloud import dialogflow_v2 as dialogflow
from dotenv import load_dotenv

logging.basicConfig(filename="testes.log", level=logging.INFO, format="%(asctime)s %(message)s")

load_dotenv()
app = Flask(__name__)

token_meta = os.getenv("TOKEN_META")
id_telefone = os.getenv("ID_TELEFONE")
token_verificacao = os.getenv("TOKEN_VERIFICACAO")
url_base = f"https://graph.facebook.com/v21.0/{id_telefone}/messages"
cabecalhos = {
    "Authorization": f"Bearer {token_meta}",
    "Content-Type": "application/json"
}
minutos_para_reativar = 30
minutos_para_saudacao = 2

salt_avaliacao = os.getenv("SALT_AVALIACAO")
minutos_entre_avaliacoes = 0

intencoes_encerramento = {"Agradecimento"}

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "credenciais_dialogflow.json"
projeto_dialogflow = os.getenv("PROJETO_DIALOGFLOW")
idioma = "pt-BR"
nome_empresa = os.getenv("NOME_EMPRESA", "nossa empresa")

def preparar_base_dados():
    conexao = sqlite3.connect('clientes.db')
    cursor = conexao.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS clientes (
            telefone TEXT PRIMARY KEY,
            status TEXT,
            ultima_interacao TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_hash TEXT NOT NULL,
            momento TEXT NOT NULL,
            solicitada_em TEXT NOT NULL,
            nota INTEGER CHECK (nota BETWEEN 1 AND 5),
            respondida_em TEXT
        )
    ''')
    try:
        cursor.execute("ALTER TABLE clientes ADD COLUMN ultima_interacao TIMESTAMP")
    except:
        pass
    conexao.commit()
    conexao.close()

def guardar_registo(telefone, status):
    conexao = sqlite3.connect('clientes.db')
    cursor = conexao.cursor()
    agora = datetime.now()
    cursor.execute('''
        INSERT INTO clientes (telefone, status, ultima_interacao)
        VALUES (?, ?, ?)
        ON CONFLICT(telefone)
        DO UPDATE SET status = ?, ultima_interacao = ?
    ''', (telefone, status, agora, status, agora))
    conexao.commit()
    conexao.close()

def ver_dados_cliente(telefone):
    conexao = sqlite3.connect('clientes.db')
    cursor = conexao.cursor()
    cursor.execute('SELECT status, ultima_interacao FROM clientes WHERE telefone = ?', (telefone,))
    resultado = cursor.fetchone()
    conexao.close()
    return resultado

preparar_base_dados()

def perguntar_ao_bot(texto, sessao):
    cliente = dialogflow.SessionsClient()
    caminho = cliente.session_path(projeto_dialogflow, sessao)
    entrada_texto = dialogflow.TextInput(text=texto, language_code=idioma)
    pesquisa = dialogflow.QueryInput(text=entrada_texto)

    try:
        resposta = cliente.detect_intent(request={"session": caminho, "query_input": pesquisa})
        return (
            resposta.query_result.fulfillment_text,
            resposta.query_result.intent.display_name,
            resposta.query_result.intent_detection_confidence
        )
    except Exception as e:
        print(f"Erro no Dialogflow: {e}")
        return "Assistente indisponível no momento.", "Erro", 0.0

def enviar_whatsapp(numero, texto):
    dados = {
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "text",
        "text": {"body": texto}
    }
    try:
        requests.post(url_base, headers=cabecalhos, json=dados)
    except Exception as e:
        print(f"Erro ao enviar mensagem: {e}")

def hash_cliente(numero):

    return hmac.new(salt_avaliacao.encode(), numero.encode(), hashlib.sha256).hexdigest()

def pode_pedir_avaliacao(cliente_hash):
    limite = (datetime.now() - timedelta(minutes=minutos_entre_avaliacoes)).strftime("%Y-%m-%d %H:%M:%S")
    conexao = sqlite3.connect('clientes.db')
    cursor = conexao.cursor()
    cursor.execute('SELECT 1 FROM avaliacoes WHERE cliente_hash = ? AND solicitada_em > ? LIMIT 1',
                   (cliente_hash, limite))
    ja_pediu = cursor.fetchone() is not None
    conexao.close()
    return not ja_pediu

def pedir_avaliacao(numero, momento):
    cliente_hash = hash_cliente(numero)
    if not pode_pedir_avaliacao(cliente_hash):
        return
    titulos = ["1 - Muito ruim", "2 - Ruim", "3 - Regular", "4 - Bom", "5 - Muito bom"]
    dados = {
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": "De 1 a 5, quão útil foi o atendimento automático?"},
            "action": {
                "button": "Avaliar",
                "sections": [{
                    "title": "Nota",
                    "rows": [{"id": f"nota_{i}", "title": t} for i, t in enumerate(titulos, 1)]
                }]
            }
        }
    }
    try:
        resposta = requests.post(url_base, headers=cabecalhos, json=dados)
        if resposta.status_code != 200:
            print(f"Erro ao pedir avaliação: {resposta.status_code}")
            return
        conexao = sqlite3.connect('clientes.db')
        cursor = conexao.cursor()
        cursor.execute('INSERT INTO avaliacoes (cliente_hash, momento, solicitada_em) VALUES (?, ?, ?)',
                       (cliente_hash, momento, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conexao.commit()
        conexao.close()
    except Exception as e:
        print(f"Erro ao pedir avaliação: {e}")

def registrar_nota(numero, nota):
    cliente_hash = hash_cliente(numero)
    conexao = sqlite3.connect('clientes.db')
    cursor = conexao.cursor()
    cursor.execute('SELECT id, momento FROM avaliacoes WHERE cliente_hash = ? AND nota IS NULL ORDER BY id DESC LIMIT 1',
                   (cliente_hash,))
    linha = cursor.fetchone()
    if not linha:
        conexao.close()
        return None
    cursor.execute('UPDATE avaliacoes SET nota = ?, respondida_em = ? WHERE id = ?',
                   (nota, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), linha[0]))
    conexao.commit()
    conexao.close()
    return linha[1]

@app.route("/", methods=["GET"])
def inicio():
    return "Servidor ativo", 200

@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        modo = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        desafio = request.args.get("hub.challenge")

        if modo == "subscribe" and token == token_verificacao:
            return desafio, 200
        return "Acesso negado", 403

    if request.method == "POST":
        try:
            corpo = request.get_json()
            for entrada in corpo.get('entry', []):
                for mudanca in entrada.get('changes', []):
                    valor = mudanca.get('value', {})
                    if 'messages' in valor:
                        for msg in valor['messages']:

                            if msg.get('type') == 'text':
                                t0 = time.perf_counter()
                                numero = msg.get('from')
                                texto_recebido = msg.get('text', {}).get('body')

                                print(f"\n[CLIENTE] {numero} enviou: {texto_recebido}")

                                if texto_recebido.strip() == "/ativar":
                                    guardar_registo(numero, "ativo")
                                    enviar_whatsapp(numero, "Bot reativado com sucesso.")
                                    print(f"[SISTEMA] Bot reativado manualmente para o número {numero}\n")
                                    continue

                                dados = ver_dados_cliente(numero)
                                status_atual = "ativo"
                                precisa_saudacao = True
                                agora = datetime.now()

                                if dados:
                                    status_bd, ultima_vez_str = dados
                                    if ultima_vez_str:
                                        ultima_vez = datetime.strptime(ultima_vez_str, "%Y-%m-%d %H:%M:%S.%f")

                                        if status_bd == "pausado":
                                            if agora - ultima_vez > timedelta(minutes=minutos_para_reativar):
                                                status_atual = "ativo"
                                            else:
                                                status_atual = "pausado"
                                        else:
                                            status_atual = status_bd

                                        if agora - ultima_vez < timedelta(minutes=minutos_para_saudacao):
                                            precisa_saudacao = False

                                if status_atual == "pausado":
                                    print(f"[SISTEMA] Mensagem ignorada. Bot está pausado para {numero}\n")
                                    latencia = time.perf_counter() - t0
                                    logging.info(f"msg='{texto_recebido}' intent=N/A conf=0.00 estado=pausado latencia_s={latencia:.2f}")
                                    continue

                                resposta_bot, nome_intencao, confianca = perguntar_ao_bot(texto_recebido, numero)

                                if precisa_saudacao:
                                    saudacao = f"Olá! Boas-vindas ao atendimento virtual da {nome_empresa}."

                                    if nome_intencao == "Default Welcome Intent":
                                        resposta_bot = saudacao
                                    else:
                                        resposta_bot = saudacao + " " + resposta_bot

                                momento_avaliacao = None
                                if nome_intencao == "Transbordo_Humano" or nome_intencao == "Servicos_loja - custom2":
                                    guardar_registo(numero, "pausado")
                                    status_atual = "pausado (transbordo)"
                                    momento_avaliacao = "transbordo"
                                    print(f"[SISTEMA] Intenção de transbordo ativada. Bot pausado para {numero}")
                                else:
                                    guardar_registo(numero, "ativo")
                                    if nome_intencao in intencoes_encerramento:
                                        momento_avaliacao = "encerramento"

                                print(f"[BOT] Respondeu (Intenção: {nome_intencao}): {resposta_bot}\n")
                                enviar_whatsapp(numero, resposta_bot)

                                latencia = time.perf_counter() - t0
                                logging.info(f"msg='{texto_recebido}' intent={nome_intencao} conf={confianca:.2f} estado={status_atual} latencia_s={latencia:.2f}")

                                if momento_avaliacao:
                                    pedir_avaliacao(numero, momento_avaliacao)

                            elif msg.get('type') == 'interactive':

                                numero = msg.get('from')
                                id_opcao = msg.get('interactive', {}).get('list_reply', {}).get('id', '')
                                if id_opcao.startswith('nota_'):
                                    try:
                                        nota = int(id_opcao.split('_')[1])
                                    except ValueError:
                                        continue
                                    momento = registrar_nota(numero, nota)
                                    if momento:
                                        enviar_whatsapp(numero, "Obrigado pela sua avaliação!")
                                        logging.info(f"avaliacao nota={nota} momento={momento}")
                                        print(f"[SISTEMA] Avaliação {nota} registrada (momento: {momento}).")

                            else:
                                t0 = time.perf_counter()
                                tipo_msg = msg.get('type')
                                latencia = time.perf_counter() - t0
                                logging.info(f"msg='[Mídia enviada: {tipo_msg}]' intent=N/A conf=0.00 estado=ignorado latencia_s={latencia:.2f}")
                                print(f"[SISTEMA] Mensagem não textual ({tipo_msg}) ignorada.")

        except Exception as e:
            print(f"Erro interno: {e}")

        return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)