# 7. O que foi testado e o que depende do hardware

Primeira geração e execução: 2026-11-15. Adaptação para o HC-SR04 e
compilação do firmware: 2026-11-18. Ambiente: Windows 11, Python 3.12.0,
g++ (MinGW-w64), PlatformIO Core 6.1.16 com `espressif32@6.9.0`.

**Nenhum ESP32 ou sensor foi conectado** ao computador. Não houve teste
elétrico, de Wi-Fi real nem de medição física. As fotos dos componentes
enviadas pela equipe foram usadas só para escolher sensor, pinos e
resistores.

## 7.1 Executado com sucesso neste ambiente

| Teste | Como | Resultado |
|---|---|---|
| Compilação do firmware, variante HC-SR04 | `pio run` com `config.h` gerado do exemplo (sem credenciais reais) | sucesso, **sem avisos** com `-Wall -Wextra`; RAM 14,3 %, flash 70,3 % |
| Compilação do firmware, variante A02YYUW | idem, com `SENSOR_TYPE = SENSOR_A02YYUW` | sucesso |
| Lógica do HC-SR04 (C++, sem Arduino) | `g++ … tests/test_hcsr04_logic.cpp` | 17 verificações: velocidade do som, conversão eco→mm, timeout do eco, mediana ímpar e par, eco ausente tolerado, poucos ecos ⇒ `timeout`, sensor desconectado ⇒ `timeout`, dispersão ⇒ `unstable` |
| Parser UART do A02YYUW + lógica de nível (C++, sem Arduino) | `g++ … tests/test_a02_parser.cpp` | 22 verificações: checksum, rejeição de quadro inválido, ressincronização, faixa, conversão em nível, classificação (≥), velocidade com `dt` real, `dt=0` |
| Backend (FastAPI + SQLite) | `pytest tests/test_backend.py` | 15 testes: os 13 anteriores mais `timeout` e `unstable` virando FALHA sem nível |
| Simulador | `pytest tests/test_simulator.py` | 6 testes |
| Features de ML | `pytest tests/test_features.py` | 6 testes |
| Pipeline de ML completo | `generate_demo_dataset → prepare_data → train → evaluate` | executou com dados simulados; o `train.py` **marcou a avaliação como ainda não válida**, como esperado |
| Backend ao vivo + simulador + painel | `backend/run.py` + `simulator.py` + navegador | painel com nível, estados, gráfico, badge MODO SIMULADO, badge SEM ATUALIZAÇÃO, CSV; sem erros no console |

Total: 27 testes Python aprovados, 39 verificações C++ aprovadas e 2
compilações do firmware bem-sucedidas.

Como repetir os testes C++ (na pasta do projeto, com g++ instalado):

```
g++ -std=c++17 -Ifirmware/lib/LevelLogic -Ifirmware/lib/HcSr04Logic tests/test_hcsr04_logic.cpp -o test_hcsr04
g++ -std=c++17 -Ifirmware/lib/A02Parser -Ifirmware/lib/LevelLogic tests/test_a02_parser.cpp -o test_a02
```

## 7.1-B Versão 1.2 (IA no ESP32 e avisos) – 2026-11-25

Desta vez o ESP32 e o HC-SR04 **estavam conectados** (porta COM6, chip
CH9102), montados pela equipe.

| Teste | Como | Resultado |
|---|---|---|
| Firmware 1.2.0 (com e sem buzzer) | `pio run` | compila sem avisos; RAM 14,4 %, flash 70,5 % |
| Gravação na placa real | `pio run -t upload` (COM6) | sucesso; serial mostra `previsao no ESP32: ATIVA` |
| IA no ESP32 = IA no Python | `pio test` **rodando na placa** com 27 casos gerados por `ml/export_c.py` | 6 testes, **6 aprovados**: mesmas features e mesma probabilidade; falha ⇒ sem previsão; já em alerta ⇒ sem previsão |
| Tempo da previsão na placa | medido no teste acima | **≈ 50 µs** por previsão |
| Sensor real respondendo | monitor serial | 5 de 5 ecos (`ok=5 bad=0`); distâncias ~505 mm e ~870 mm com o sensor solto na mesa ⇒ `out_of_range` (FALHA), como esperado com `REF_DISTANCE_MM = 300` |
| Backend 1.2 (aviso, Telegram com envio falso, antecedência, migração do banco) | `pytest` | **43 testes aprovados** (27 anteriores + 16 novos) |
| Painel `/explicar` ao vivo | backend + `simulador fast_rise` + navegador | pré-alerta, alerta, "por que a IA disse isso", tabela de antecedência e mensagens; sem erros |
| Antecedência (dados **simulados**) | `ml/lead_time.py --only-test` e painel | IA avisou 40 s antes no ensaio de teste que chegou ao alerta; demonstração ao vivo: 42 s (IA) e 27 s (tendência). **Não** são resultados da bancada |

Não foi possível nesta data: rodar de novo os testes C++ no PC
(`tests/*.cpp`), porque o Windows passou a bloquear o `g++` (política de
Controle de Aplicativos). A lógica da previsão foi testada na própria placa.

Ainda NÃO testado na v1.2: Wi-Fi conectando (`wifi=OFF` com a rede de casa:
conferir nome/senha/2,4 GHz), pré-alerta com água de verdade, buzzer
montado, envio real ao Telegram (sem token configurado), hotspot do notebook.

### Versão 1.3 (ponte USB) – 2026-11-25

| Teste | Como | Resultado |
|---|---|---|
| Firmware 1.3.0 gravado na placa | `pio run -t upload` | sucesso; escreve `@JSON {...}` no cabo a cada leitura |
| Ponte USB com o ESP32 real | `backend/serial_bridge.py` (achou a COM6 sozinha) | leituras chegando ao backend `via usb`, painel em MODO REAL, 5 medidas brutas e monitor serial visíveis no `/explicar` |
| Leitura real vista no painel | sensor solto na mesa | medidas 567/564/505/487/493 mm ⇒ `unstable` (80 mm de diferença) ⇒ FALHA, explicada na tela |
| Backend (pings, via, log serial, repetição USB + Wi-Fi) | `pytest` | 48 testes aprovados |

## 7.2 NÃO testado (depende do hardware)

| Item | Motivo | Como a equipe testa |
|---|---|---|
| Gravação na placa, porta COM, drivers | sem placa conectada | manual 03 |
| Divisor de tensão do Echo e nível de 5 V no trilho + | sem multímetro e sem placa | checklist 1.2-A do manual 01 |
| Resposta do seu HC-SR04 ao Trig de 3,3 V | sem sensor | monitor serial: `q=ok` e `ok=5` |
| Distância medida coerente com a régua | sem bancada | calibração 2.13 e planilhas |
| Eco de parede, ondulação, `unstable` em uso real | sem bancada | observar `q=` durante os ensaios |
| Conexão Wi-Fi, reconexão, envio HTTP, timeouts | sem placa e rede | desligar o roteador ou o backend durante um ensaio (E07) |
| LEDs e estados físicos | sem placa | teste de boot (3 LEDs piscam) e ensaios E03–E06 |
| Validade do modelo de ML | sem dados reais | repetir o pipeline com `--source real` após ≥ 8 ensaios |
| Consumo de memória e tempo de loop no ESP32 em execução | sem placa | observar `[http]` e os intervalos no serial |

## 7.3 Riscos conhecidos a observar na primeira energização

1. **Echo em 5 V.** Se o divisor estiver errado ou ausente, o GPIO recebe 5 V.
   Siga a ordem da seção 2.11 do manual 02.
2. Pinagem da placa genérica: use sempre a serigrafia (D18, D19, D25, D26,
   D27, VIN, GND).
3. Cada leitura do HC-SR04 leva cerca de 0,3 a 0,4 s (5 medidas espaçadas de
   60 ms). Durante esse tempo o LED de FALHA não pisca. Não afeta a medição.
4. `HTTPClient` bloqueia até `HTTP_TIMEOUT_MS` (2 s) quando o backend está
   fora do ar. A aquisição continua a cada 5 s, mas o LED de FALHA pisca em
   ritmo irregular durante o timeout.
5. `String(...)` no `Serial.printf` do loop aloca memória. Em execuções de
   muitas horas, monitore o heap (`ESP.getFreeHeap()`) se notar reinícios.
