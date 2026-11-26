# 5. Roteiro de testes físicos e registro de resultados

Preencha `data/planilha_testes_fisicos.csv` durante os ensaios e
`data/planilha_calibracao.csv` na calibração. Depois:

```powershell
python tests\analisar_resultados_fisicos.py --testes data\planilha_testes_fisicos.csv --calibracao data\planilha_calibracao.csv
```

O script calcula erro absoluto, MAE, RMSE, taxa de concordância de estado e
gera gráficos em `data/resultados/`. Ele **não** inventa nada: só processa o
que você digitou. Exporte também o CSV do backend (botão no painel) de cada
ensaio e guarde em `data/` com o mesmo nome do ensaio.

## Colunas da planilha de testes

| Coluna | Preencher com |
|---|---|
| ensaio | nome/ID do ensaio no painel (ex.: `E03`) |
| cenario | `estavel`, `subida_lenta`, `subida_rapida`, `descida`, `falha_sensor`, `perda_rede`, `calibracao` |
| instante | hora local hh:mm:ss ou `uptime_ms` do serial |
| nivel_ref_regua_cm | leitura da régua (olho no nível da água) |
| nivel_medido_cm | nível mostrado no painel/serial no mesmo instante |
| erro_abs_cm | deixe vazio: o script calcula |
| estado_esperado | NORMAL / ATENCAO / ALERTA / FALHA conforme os limiares configurados |
| estado_observado | o que o LED/painel mostrou |
| origem | `real` ou `simulada` |
| observacoes | tudo que for relevante (ondulação, respingo, demora, eco de parede) |

## Ensaios sugeridos (mínimo)

| Ensaio | Cenário | Procedimento | Registrar |
|---|---|---|---|
| E01 | calibracao | 2.13 do manual de montagem: 5 alturas × 5 leituras | planilha de calibração |
| E02 | estavel | nível fixo em ~5 cm por 3 min | 6+ linhas (1 a cada 30 s); variação observada |
| E03 | subida_lenta | encher ~1 cm/min do vazio até passar ATENÇÃO | linha a cada 30 s; instante em que o LED amarelo acendeu e nível da régua nesse instante |
| E04 | subida_rapida | encher rápido do vazio até ALERTA | idem; velocidade mostrada; instante do LED vermelho |
| E05 | descida | esvaziar com a jarra (ou sifão) de ALERTA até NORMAL | transição dos estados |
| E06 | falha_sensor | em nível fixo, retirar o fio Vcc do HC-SR04 do trilho + por 30 s e recolocar (Gnd sempre ligado). Com o A02YYUW, cobrir a face do sensor | estado FALHA aparece? tempo até aparecer? volta ao normal? |
| E07 | perda_rede | desligar o backend 60 s durante subida | LEDs continuam? painel marca SEM ATUALIZAÇÃO? leituras perdidas (ver lacunas de `seq` no CSV) |
| E08 | repeticao | repetir E03 e E04 pelo menos 2× cada | para o ML por ensaio e para medir repetibilidade |

Para cada ensaio, crie-o no painel **antes** de começar (origem REAL) e
encerre-o ao terminar: o `trial_id` fica gravado em todas as leituras.

## Dicas de registro

- Leia a régua com a superfície parada; anote a hora do relógio do notebook
  (mesma referência do `received_at`).
- Fotografe a montagem e a régua em 2–3 alturas (para o artigo).
- Anote a temperatura ambiente aproximada (a velocidade do som varia com ela).
- Registre o tamanho do recipiente e a distância de referência usada.
