# Chatbot de atendimento via WhatsApp

Chatbot de atendimento para WhatsApp desenvolvido em Python/Flask, como projeto final do curso de Análise e Desenvolvimento de Sistemas (UNISINOS). Ele recebe mensagens pela WhatsApp Cloud API (Meta), interpreta a intenção do cliente com o Dialogflow e responde automaticamente.

## O que ele faz

- Responde perguntas frequentes usando intenções do Dialogflow (pt-BR).
- Envia uma saudação quando o cliente volta a falar depois de alguns minutos.
- Transfere a conversa para um atendente humano: o bot pausa para aquele cliente e volta sozinho após 30 minutos, ou quando o atendente envia `/ativar`.
- Pede uma avaliação de 1 a 5 ao fim do atendimento e salva as notas no banco SQLite. O número do cliente é guardado apenas como hash.
- Registra um log com a intenção detectada, a confiança e o tempo de resposta.

## Tecnologias

Python, Flask, WhatsApp Cloud API (Meta), Dialogflow, SQLite e Cloudflare (túnel para expor o webhook).

## Como rodar

1. Instale o Python 3 e baixe o projeto.
2. Crie e ative um ambiente virtual:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
3. Instale as dependências:
   ```
   pip install -r requirements.txt
   ```
4. Copie o arquivo `.env.example` para `.env` e preencha as variáveis:

   | Variável | Para que serve |
   |---|---|
   | `TOKEN_META` | Token de acesso da WhatsApp Cloud API |
   | `ID_TELEFONE` | ID do número de telefone na API |
   | `TOKEN_VERIFICACAO` | Texto que você define para validar o webhook |
   | `SALT_AVALIACAO` | Texto secreto usado no hash dos números |
   | `PROJETO_DIALOGFLOW` | ID do projeto no Dialogflow |
   | `NOME_EMPRESA` | Nome usado na saudação (opcional) |

5. Coloque o arquivo de credenciais do Dialogflow na pasta do projeto com o nome `credenciais_dialogflow.json`.
6. Inicie o servidor:
   ```
   python app.py
   ```
7. Exponha a porta 5000 com um túnel (Cloudflare ou ngrok) e cadastre `https://SEU-ENDERECO/webhook` como webhook no painel da Meta, usando o mesmo valor de `TOKEN_VERIFICACAO`.

## Arquivos

- `app.py`: servidor Flask, webhook e lógica do atendimento.
- `testar_api.py`: testa a conexão com a API da Meta (número, inscrição do app e envio de mensagem de teste). Uso: `python testar_api.py numero`, `ver`, `inscrever`, `template` ou `override`. Requer também `WABA_ID` e `CELULAR_TESTE` no `.env`.
- `ver_avaliacoes.py`: mostra as avaliações salvas e o resumo das notas. Com `python ver_avaliacoes.py limpar`, esvazia a tabela.

## Segurança

Chaves, credenciais, banco de dados e logs não fazem parte do repositório (veja o `.gitignore`).