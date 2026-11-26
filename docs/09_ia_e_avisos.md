# 9. IA no ESP32, pré-alerta e avisos para as pessoas (versão 1.2)

## 9.1 A ideia em uma frase

O ESP32 **prevê sozinho**, sem notebook e sem internet, se a água vai chegar
ao nível de alerta nos próximos 30 segundos. Se a chance for alta, ele entra
em **PRÉ-ALERTA** antes de a água chegar ao limite. O backend transforma isso
numa **mensagem em linguagem simples** que pode ir para um grupo do Telegram.
A **antecedência do aviso** (quantos segundos antes) é medida em cada ensaio.

## 9.2 O que é IA e o que não é

| Parte | É IA? | Como funciona |
|---|---|---|
| Atenção (8 cm) e alerta (12 cm) | **Não** | regra fixa de limiar, igual a um alarme comum |
| Tempo estimado até o alerta | **Não** | conta simples: quanto falta ÷ velocidade de subida |
| Regra de tendência (comparação) | **Não** | extrapola a velocidade por 30 s |
| Chance de chegar ao alerta em 30 s | **Sim** | regressão logística treinada com ensaios (`ml/train.py`) |
| Mensagem para as pessoas | **Não** | texto montado a partir do estado (`backend/app/advisor.py`) |

A regressão logística é um modelo de aprendizado de máquina pequeno: soma
ponderada de 9 dados das últimas leituras, passada por uma função que dá um
número entre 0 e 1 (a chance). Os pesos são aprendidos dos ensaios. Por ser
pequena, roda no ESP32 em cerca de **0,05 ms** (medido na placa) e dá para
**explicar** cada previsão (painel `/explicar`, quadro "Por que a IA disse isso").

Os 9 dados (iguais no Python e no ESP32, `ml/features.py` e
`firmware/lib/Predictor/Predictor.h`):

| Dado | Significado |
|---|---|
| nível atual | cm de água agora |
| quanto falta para o alerta | alerta − nível |
| velocidade na última leitura | cm/min entre as 2 últimas leituras boas |
| velocidade média em 30 s | inclinação da reta nas leituras dos últimos 30 s |
| quanto subiu em 10 s / em 30 s | variação do nível |
| fração de leituras boas | quantas das últimas leituras não falharam |
| nº de leituras boas | idem, em número |
| tempo desde a leitura anterior | detecta buracos no envio |

Regras de segurança, testadas:
- leitura com **falha → sem previsão** (a falha nunca vira "risco baixo");
- nível **já no alerta → sem previsão** (a regra de limiar já avisa);
- o pré-alerta **não substitui** os limites: só acontece em NORMAL ou ATENÇÃO.

## 9.3 Sinais no ESP32

| Situação | LEDs | Buzzer (se ligado) |
|---|---|---|
| NORMAL | verde aceso | mudo |
| ATENÇÃO | amarelo aceso | mudo |
| **PRÉ-ALERTA** | LED do estado aceso + **vermelho piscando rápido** | bipe curto a cada 3 s |
| ALERTA | vermelho aceso | bipe a cada 1 s |
| FALHA | vermelho e amarelo piscando juntos | mudo |

No monitor serial a linha mostra `estado=NORMAL+PRE-ALERTA p=0.83 eta=25s`.

## 9.4 Treinar com os SEUS ensaios e mandar o modelo para o ESP32

O modelo que vem no projeto foi treinado **só com dados simulados**. É uma
demonstração. Para virar resultado do trabalho:

1. Faça os ensaios físicos (manual 05). Para a IA, o mínimo é **8 enchimentos**
   criados como ensaios no painel: subidas rápidas, lentas e alguns que param
   antes do alerta.
2. Na pasta do projeto, com o backend desligado:
   ```
   .venv\Scripts\python.exe ml\prepare_data.py --source real
   .venv\Scripts\python.exe ml\train.py
   .venv\Scripts\python.exe ml\evaluate.py
   .venv\Scripts\python.exe ml\export_c.py
   .venv\Scripts\python.exe ml\lead_time.py --source real --only-test
   ```
3. Grave o firmware de novo (VS Code → Upload). O ESP32 passa a usar o modelo novo.
4. Opcional, para provar que o ESP32 calcula igual ao Python: com a placa no
   USB, `pio test` na pasta `firmware` (ou o botão "Test" do PlatformIO).
   Depois grave o firmware normal de novo.

Os relatórios ficam em `ml/reports/` (`metrics.md` e `lead_time.md`).
`train.py` avisa quando a avaliação ainda não é válida (poucos ensaios, poucos
exemplos positivos, só dados simulados). **Use no trabalho só os números de
`--source real --only-test`.**

## 9.5 Antecedência do aviso: o número que mostra se ajuda as pessoas

Para cada ensaio que chegou ao alerta:

```
antecedência = horário em que a água chegou ao alerta − horário do 1º aviso
```

| Método | O que é |
|---|---|
| alarme comum | avisa quando chega ao alerta: **0 s** (referência) |
| tendência | regra simples, não é IA |
| IA no ESP32 | pré-alerta calculado na placa |
| IA no servidor | mesma IA recalculada no notebook (confere a placa) |

Ensaios que **não** chegaram ao alerta mostram **alarmes falsos**. Um bom
resultado tem antecedência alta **e** poucos alarmes falsos. O painel
`/explicar` mostra a tabela ao vivo e `ml/lead_time.py` gera o relatório.

Exemplo com dados **simulados** (demonstra o método, **não** é resultado da
bancada): no ensaio de teste que subiu até o alerta, a IA avisou 40 s antes e
a regra de tendência 30 s antes; nos 7 ensaios de teste sem alerta, a IA não
deu alarme falso e a tendência deu 1.

## 9.6 Ativar as mensagens no Telegram (gratuito, opcional)

1. No Telegram, abra uma conversa com **@BotFather**, envie `/newbot`, escolha
   um nome. Ele responde com um **token** (algo como `123456:ABC...`).
   **Não mande esse token para ninguém** e não coloque no código.
2. Crie um grupo (ex.: "Alerta bancada"), adicione o seu bot e envie qualquer
   mensagem no grupo.
3. No navegador, abra `https://api.telegram.org/botSEU_TOKEN/getUpdates`
   (troque SEU_TOKEN). Procure `"chat":{"id":-100...`: esse número (com o
   sinal de menos) é o **chat_id**.
4. Crie o arquivo `backend\config.local.json` com:
   ```json
   {"telegram_token": "SEU_TOKEN", "telegram_chat_id": "-100SEU_CHAT_ID"}
   ```
   Esse arquivo está no `.gitignore` e **não entra no ZIP**.
5. Reinicie o backend (`iniciar.bat`). No `/explicar`, clique em
   **Enviar mensagem de teste**.

Quando as mensagens saem: só quando o aviso **muda** para pré-alerta, alerta
ou falha, e quando volta ao normal depois disso. Mensagem repetida do mesmo
tipo espera 60 s. Dados simulados saem marcados com `[SIMULAÇÃO]`. Toda
mensagem termina com "protótipo acadêmico de bancada; não substitui a Defesa
Civil". Sem internet, o envio falha em segundo plano e o resto continua
funcionando (os LEDs não dependem disso).

## 9.7 Limitações (diga isso na apresentação)

- O modelo só vale para a bancada em que foi treinado (recipiente, sensor,
  forma de encher). Num córrego real a dinâmica é outra: precisaria de dados
  do local, chuva a montante e validação com a Defesa Civil.
- Com leituras a cada 5 s, o horizonte de 30 s tem só 6 leituras à frente.
- Um único sensor é um único ponto de falha; por isso a FALHA é mostrada e
  avisada, nunca escondida.
