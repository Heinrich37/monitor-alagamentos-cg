# 8. Levar o projeto para o notebook e apresentar

## 8.1 O que instalar no notebook (uma vez)

| Programa | Para quê | Onde |
|---|---|---|
| Python 3.12 | backend, painel, IA | <https://www.python.org/downloads/> (marque **Add python.exe to PATH**) |
| VS Code | editar e gravar o ESP32 | <https://code.visualstudio.com> |
| Extensão **PlatformIO IDE** | compilar e gravar | dentro do VS Code, aba Extensões |
| Driver USB da placa | o Windows reconhecer o ESP32 | a sua placa usa o chip **CH9102** (apareceu como "USB-Enhanced-SERIAL CH9102"); se o notebook não reconhecer, instale o driver CH9102/CH343 da WCH |

## 8.2 Copiar o projeto

1. No computador atual, use o arquivo `nivel_agua_bancada.zip` da pasta do
   projeto (pendrive, Google Drive ou e-mail para você mesmo).
2. No notebook, extraia para uma pasta **com caminho curto**, por exemplo
   `C:\projeto` (caminhos muito longos quebram o Python no Windows).
3. Dê dois cliques em **`instalar.bat`**. Ele cria o ambiente Python e roda os
   testes. Demora alguns minutos na primeira vez.

O ZIP **não leva** o `firmware\include\config.h` (senha do Wi-Fi) nem o
`backend\config.local.json` (token do Telegram). No notebook, crie de novo:
copie `config.example.h` para `config.h` e preencha.

## 8.3 Usar no dia a dia

| Quero... | Faço |
|---|---|
| ligar o sistema | dois cliques em **`iniciar.bat`** (abre o navegador em `/explicar`) |
| demonstrar sem o ESP32 | com o `iniciar.bat` aberto, dois cliques em **`simular_enchente.bat`** |
| gravar o ESP32 | VS Code → abrir a pasta `firmware` → **→ Upload** |
| ver o que o ESP32 faz | VS Code → **🔌 Serial Monitor** |
| painel completo (ensaios, CSV) | botão **Painel completo** no `/explicar`, ou <http://localhost:8000> |

## 8.3-B Ver tudo pelo cabo USB (sem Wi-Fi)

O `iniciar.bat` abre também a janela **"Ponte USB"**. Ela lê o ESP32 pelo cabo
e manda as leituras ao painel. Com isso o painel `/explicar` mostra, ao vivo:

- **O que o sensor viu agora:** as 5 medidas de cada leitura, qual foi usada
  (mediana) e por que a leitura foi aceita ou virou FALHA;
- **Monitor serial do ESP32:** as mesmas mensagens do Serial Monitor do VS Code;
- todo o resto (nível, IA, avisos), com "via cabo USB" no canto.

Isso funciona **sem Wi-Fi**. É o plano mais simples para a apresentação: ESP32
ligado no notebook pelo cabo, `iniciar.bat`, pronto.

Atenção: enquanto a ponte estiver aberta, a porta COM fica ocupada. Para
**gravar** o ESP32 ou abrir o Serial Monitor do VS Code, **feche a janela
"Ponte USB"** antes. Depois, rode `iniciar.bat` de novo.

## 8.4 No dia da apresentação: use o notebook como roteador

Se for usar o ESP32 **pelo cabo USB** (seção 8.3-B), pule esta seção.

O Wi-Fi do local da apresentação é desconhecido (pode ser 5 GHz, ter senha
de portal ou bloquear aparelhos entre si). O jeito mais seguro é o **notebook
criar a própria rede**, e o ESP32 conectar nela:

1. Windows: **Configurações → Rede e Internet → Hotspot móvel**.
2. Em **Editar**: nome (ex.: `bancada`), senha, e **Banda: 2,4 GHz**.
3. Ligue o hotspot.
4. No `firmware\include\config.h`:
   ```c
   #define WIFI_SSID        "bancada"
   #define WIFI_PASSWORD    "a senha que você escolheu"
   #define BACKEND_HOST     "192.168.137.1"
   ```
   (`192.168.137.1` é o endereço padrão do notebook no hotspot do Windows.
   Confira com `ipconfig`: é o IPv4 do adaptador "Conexão Local* ...").
5. Grave o ESP32 (**Upload**) **em casa, antes**, e teste uma vez.
6. No monitor serial deve aparecer `[wifi] conectado` e `[http] POST ... -> 201`.

Se aparecer `[http] erro` com o hotspot ligado, o firewall do Windows está
bloqueando. Libere a porta 8000 **só para a rede do hotspot** (PowerShell como
administrador):

```
New-NetFirewallRule -DisplayName "Monitor nivel hotspot" -Direction Inbound -Protocol TCP -LocalPort 8000 -RemoteAddress 192.168.137.0/24 -Action Allow
```

Depois da apresentação, se quiser remover:
`Remove-NetFirewallRule -DisplayName "Monitor nivel hotspot"`.

O Telegram precisa de internet: o notebook pode estar ao mesmo tempo no Wi-Fi
do local (ou no 4G do celular por cabo/USB) e compartilhando pelo hotspot. Sem
internet, tudo funciona, menos a mensagem do Telegram.

## 8.5 Checklist do dia

- [ ] ESP32 gravado com o hotspot e testado em casa
- [ ] Notebook carregado; hotspot em 2,4 GHz ligado
- [ ] `iniciar.bat` aberto; `/explicar` no navegador em tela cheia (F11)
- [ ] Recipiente, régua, jarra com água, toalha
- [ ] Plano B: `simular_enchente.bat` (mostra "MODO SIMULADO")
- [ ] Mensagem de teste do Telegram enviada antes de começar (se for usar)
