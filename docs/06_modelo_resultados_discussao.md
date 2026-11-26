# 6. Modelo da seção "Resultados e discussão"

Campos entre `[colchetes]` devem ser preenchidos com o que foi efetivamente
medido/observado. **Não há valores pré-preenchidos de precisão, taxa de
acerto, fotos ou testes físicos**: nada disso foi realizado na geração deste
projeto. Remova os itens que não forem executados.

---

## 6.1 Resultados dos testes de software

Os testes automatizados do repositório (`python -m pytest` e o teste nativo
do parser em C++) verificaram, sem hardware: [listar os grupos de testes
executados pela equipe e a data]. Resultado: [N] testes executados, [N]
aprovados, [N] reprovados (ver `docs/07_testado_vs_hardware.md` para a lista
do que cada grupo cobre).

| Grupo | Nº de testes | Resultado | Observação |
|---|---|---|---|
| Lógica do HC-SR04 (C++ nativo) | [ ] | [ ] | conversão eco→mm, mediana, sem eco, dispersão |
| Parser UART A02YYUW (C++ nativo) | [ ] | [ ] | checksum, ressincronização, faixa |
| API/backend (FastAPI + SQLite) | [ ] | [ ] | validação, duplicatas, ensaios, CSV, dispositivo sem atualização |
| Simulador | [ ] | [ ] | compatibilidade do payload com a API |
| Features de ML | [ ] | [ ] | uso exclusivo do passado; falha ⇒ sem previsão |

Discussão: [o que os testes garantem e o que não garantem — p.ex. não
garantem o comportamento elétrico do sensor nem a estabilidade do Wi-Fi].

## 6.2 Resultados de simulação

Cenários executados com o simulador (`simulator/simulator.py`) contra o
backend: [listar cenários, duração, intervalo]. Em todos, os registros foram
marcados como `simulated` e o painel exibiu "MODO SIMULADO".

| Cenário | Duração (s) | Leituras | Estados observados no painel | Comportamento esperado atendido? |
|---|---|---|---|---|
| estável | [ ] | [ ] | [ ] | [ ] |
| subida lenta | [ ] | [ ] | [ ] | [ ] |
| subida rápida | [ ] | [ ] | [ ] | [ ] |
| descida | [ ] | [ ] | [ ] | [ ] |
| ruído | [ ] | [ ] | [ ] | [ ] |
| falha de leitura | [ ] | [ ] | [ ] | [ ] |
| interrupção de envio | [ ] | [ ] | [ ] | [ ] |

Discussão: [o que a simulação demonstra: integridade do fluxo
API→banco→painel, tratamento de falha e de ausência de dados; e o que **não**
demonstra: nada sobre o sensor físico, eco de parede, ruído real, Wi-Fi].

## 6.3 Resultados físicos (bancada)

Montagem: [sensor usado (HC-SR04 ou A02YYUW), recipiente (dimensões), distância de referência (mm),
limiares (cm), posição do sensor, temperatura ambiente, data]. Foto(s):
[inserir, se tiradas].

### 6.3.1 Calibração com régua

Fonte: `data/resultados/calibracao.md` (gerado de `planilha_calibracao.csv`).

| Altura de referência (cm) | Média medida (cm) | Desvio (cm) | Erro (cm) |
|---|---|---|---|
| [ ] | [ ] | [ ] | [ ] |
| … (≥ 5 alturas) | | | |

MAE: [ ] cm · viés médio: [ ] cm · repetibilidade (desvio médio): [ ] cm.
Discussão: [erro sistemático vs. aleatório; efeito da parede; se o offset foi
corrigido em `REF_DISTANCE_MM`].

### 6.3.2 Ensaios dinâmicos

Fonte: `data/resultados/metricas_testes.md`.

| Ensaio | Cenário | Nº medidas | MAE (cm) | Erro máx. (cm) | Concordância de estado | Observações |
|---|---|---|---|---|---|---|
| E02 | estável | [ ] | [ ] | [ ] | [ ] | [ ] |
| E03 | subida lenta | [ ] | [ ] | [ ] | [ ] | [ ] |
| E04 | subida rápida | [ ] | [ ] | [ ] | [ ] | [ ] |
| E05 | descida | [ ] | [ ] | [ ] | [ ] | [ ] |
| E06 | falha de sensor | – | – | – | [ ] | [tempo até FALHA; retorno] |
| E07 | perda de rede | – | – | – | [ ] | [LEDs continuaram? lacunas de seq] |

Velocidade de subida: [comparar a velocidade mostrada com a estimada pela
régua/cronômetro em E03/E04].

Discussão: [limitações observadas: ondulação da superfície, atraso entre o
cruzamento real e o LED (intervalo de 5 s), ruído, dependência do
recipiente; o que isso implica para um uso real, sem extrapolar para o
córrego].

## 6.4 Avaliação do módulo de IA (experimental)

Tarefa: prever se o nível atingirá o limiar de alerta em 30 s. Dados usados:
[somente simulados / reais / ambos]; ensaios de treino: [N]; de teste: [N];
exemplos de teste: [N] (positivos: [N]). Fonte: `ml/reports/metrics.md`.

| Métrica | Modelo | Regra simples (extrapolação linear) |
|---|---|---|
| acurácia | [ ] | [ ] |
| precisão | [ ] | [ ] |
| recall | [ ] | [ ] |
| F1 | [ ] | [ ] |

Matriz de confusão (modelo): TN=[ ] FP=[ ] FN=[ ] TP=[ ].

Validade: [transcrever o veredito do `train.py`: "avaliação válida" ou a lista
de motivos pelos quais ainda não é válida — p.ex. apenas dados simulados,
poucos positivos]. Enquanto só houver dados simulados, apresente o modelo
como **demonstração do pipeline**, não como resultado preditivo.

Discussão: [o modelo supera a regra simples? em quê? vale a complexidade?
limitações: horizonte curto, dados de bancada, ausência de variáveis
hidrológicas reais (chuva, vazão)].

## 6.5 Limitações gerais

- Protótipo de bancada; sem validação em campo; não é sistema operacional de
  previsão de alagamento.
- Estados NORMAL/ATENÇÃO/ALERTA são regras de limiar; não são IA.
- Relógio do ESP32 não sincronizado: ordenação pelo horário de recebimento.
- [outras limitações observadas pela equipe]

## 6.6 Trabalhos futuros

[p.ex. sensor em campo com proteção, alimentação autônoma, LoRa/4G, dados
pluviométricos, validação com séries históricas do Córrego Segredo.]
