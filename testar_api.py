import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TOKEN_META")
PHONE_ID = os.getenv("ID_TELEFONE")
WABA_ID = os.getenv("WABA_ID")
CELULAR_TESTE = os.getenv("CELULAR_TESTE")  # DDI + DDD + número, só dígitos

BASE = "https://graph.facebook.com/v21.0"
H = {"Authorization": f"Bearer {TOKEN}"}


def mostrar(r):
    print(r.status_code)
    print(r.text, "\n")


def ver_override_numero():
    mostrar(requests.get(
        f"{BASE}/{PHONE_ID}",
        headers=H,
        params={"fields": "webhook_configuration"},
    ))


def checar_numero():
    mostrar(requests.get(f"{BASE}/{PHONE_ID}", headers=H))


def ver_inscricao():
    mostrar(requests.get(f"{BASE}/{WABA_ID}/subscribed_apps", headers=H))


def inscrever_app():
    mostrar(requests.post(f"{BASE}/{WABA_ID}/subscribed_apps", headers=H))


def enviar_template():
    body = {
        "messaging_product": "whatsapp",
        "to": CELULAR_TESTE,
        "type": "template",
        "template": {"name": "hello_world", "language": {"code": "en_US"}},
    }
    mostrar(requests.post(f"{BASE}/{PHONE_ID}/messages", headers=H, json=body))


if __name__ == "__main__":
    acoes = {
        "numero": checar_numero,
        "ver": ver_inscricao,
        "inscrever": inscrever_app,
        "template": enviar_template,
        "override": ver_override_numero,
    }
    if len(sys.argv) < 2 or sys.argv[1] not in acoes:
        print("Uso: python testar_api.py [" + " | ".join(acoes) + "]")
    else:
        acoes[sys.argv[1]]()