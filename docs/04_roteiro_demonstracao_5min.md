# 4. Roteiro de demonstração (5 minutos)

**Preparar antes (não conta no tempo):** backend rodando, painel aberto em tela
cheia, ESP32 ligado e enviando (badge **MODO REAL**), recipiente vazio com
régua, jarra cheia, ensaio REAL criado no painel com o nome "demonstração".
Tenha um segundo terminal pronto com o comando do simulador.

| Min | Ação | O que mostrar / dizer |
|---|---|---|
| 0:00–0:40 | Apresentar a bancada | ESP32, sensor acima do recipiente, 3 LEDs. "Protótipo de bancada para monitorar nível e sinalizar risco por regras de limiar; **não** é sistema operacional de previsão de alagamento; Córrego Segredo é a referência territorial." |
| 0:40–1:20 | Estado inicial | Painel: nível ≈ 0 cm, distância medida ≈ referência, estado NORMAL, LED verde, badge MODO REAL, última atualização "há 2 s". Mostrar monitor serial com `q=ok`. |
| 1:20–2:30 | Subida lenta → ATENÇÃO | Despejar água devagar pela parede. Gráfico sobe; velocidade em cm/min aparece; ao cruzar o limiar de atenção: LED amarelo, estado ATENÇÃO no dispositivo **e** no servidor. Comentar que o servidor reclassifica de forma independente. |
| 2:30–3:15 | Subida rápida → ALERTA | Despejar mais rápido. Velocidade aumenta; (se houver modelo) a previsão experimental indica "atingirá alerta em 30 s"; ao cruzar: LED vermelho, ALERTA. Frisar: "previsão é experimental, treinada com dados simulados". |
| 3:15–3:45 | Falha de sensor | Puxar o fio **Vcc** do HC-SR04 do trilho + (o Gnd continua ligado): sem eco → `q=timeout` → estado **FALHA** em até 2 leituras (~10 s), amarelo+vermelho piscando, painel mostra "FALHA", nível **não** vai a zero. Recolocar o fio: volta. Não cubra o HC-SR04 com a mão: ele mede a mão como água muito alta e mostra ALERTA. |
| 3:45–4:20 | Perda de rede | Desligar o backend (Ctrl+C) ou o Wi-Fi do notebook por 20 s: ESP32 continua medindo e sinalizando (serial: "sem Wi-Fi, leitura não enviada"); painel mostra **SEM ATUALIZAÇÃO**. Religar: envio retoma. |
| 4:20–4:50 | Simulador e dados | Rodar `python simulator\simulator.py --scenario fast_rise --interval 1 --duration 20`; trocar o dispositivo no painel para `sim-01`: badge **MODO SIMULADO**. Clicar "CSV do ensaio": arquivo exportado. |
| 4:50–5:00 | Fechamento | "Resultados físicos vêm da planilha de ensaios; a avaliação da IA só será válida com dados reais suficientes." |

Plano B: se o ESP32 falhar na hora, repita os passos 2–4 com o simulador
(`slow_rise`, `fast_rise`, `sensor_fault`, `outage`) e diga explicitamente que
é simulação.
