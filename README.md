# Monitor de nível de água e sinalização de risco – protótipo de bancada

Projeto acadêmico (Análise e Desenvolvimento de Sistemas) sobre alagamentos em
Campo Grande/MS, com o Córrego Segredo como referência territorial, usando
Internet das Coisas (ESP32 + sensor ultrassônico HC-SR04, com suporte
alternativo ao A02YYUW) e um módulo
experimental de aprendizado de máquina.

> **Escopo:** versão de bancada, para demonstração em recipiente com água.
> **Não** há validação em campo e o sistema **não** deve ser apresentado como
> previsão operacional de alagamentos reais. Os estados NORMAL/ATENÇÃO/ALERTA
> são regras de limiar configuráveis (não são IA). O módulo de IA é
> experimental e, com dados simulados, é apenas demonstração.

## Novidade da versão 1.2: aviso antecipado que chega às pessoas

- **IA dentro do ESP32:** o próprio ESP32 calcula, sem notebook e sem
  internet, a chance de a água chegar ao alerta nos próximos 30 s (regressão
  logística exportada por `ml/export_c.py`). Chance alta = **PRÉ-ALERTA**
  (vermelho pisca rápido; buzzer opcional). Testado na placa: mesmo resultado
  do Python, cerca de 0,05 ms por previsão.
- **Mensagem em linguagem simples** e, opcionalmente, no **Telegram**
  (gratuito), só quando a situação muda; falha do sensor também é avisada.
- **Antecedência do aviso medida** em cada ensaio: quantos segundos antes do
  alerta a IA avisou, comparada com o alarme comum e com a regra de tendência.
- **Painel explicativo** em `http://localhost:8000/explicar`: mostra passo a
  passo, com os números reais, como a leitura vira aviso e por que a IA decidiu.
- **Ver tudo pelo cabo USB (v1.3):** `iniciar.bat` abre a ponte USB; o painel
  mostra as 5 medidas brutas do sensor e o monitor serial, mesmo sem Wi-Fi.
- **Notebook:** `instalar.bat` (uma vez), `iniciar.bat` (todo dia),
  `simular_enchente.bat` (demonstração sem o ESP32).

Detalhes: [`docs/09_ia_e_avisos.md`](docs/09_ia_e_avisos.md) ·
apresentação: [`docs/08_notebook_e_apresentacao.md`](docs/08_notebook_e_apresentacao.md).

## Arquitetura

```
 HC-SR04 ──Trig/Echo──► ESP32 (firmware Arduino/PlatformIO) ──HTTP JSON (Wi-Fi local)──► Backend FastAPI
 (ou A02YYUW por UART)       │ 3 LEDs (verde/amarelo/vermelho)                              │ SQLite (data/nivel.db)
    │                        │ regras de limiar + velocidade (cm/min)                       │ painel HTML/CSS/JS (sem CDN)
    └── nível = REF − dist   └── estado FALHA explícito                                     │ CSV, ensaios, stale, ML opcional
 simulator/simulator.py ───── mesmo JSON, source="simulated" ──────────────────────────────┘
```

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `firmware/` | projeto PlatformIO (ESP32, Arduino). `include/config.example.h` → copiar para `config.h` |
| `backend/` | FastAPI + SQLite + painel (`static/`). `run.py` inicia o servidor |
| `simulator/` | simulador com 7 cenários, compatível com a API |
| `ml/` | features, preparação, treino, avaliação, modelo de demonstração |
| `tests/` | testes Python (pytest), teste nativo C++ do parser, script de análise dos resultados físicos |
| `docs/` | manuais (verificação técnica, montagem, Windows, demonstração, testes físicos, modelo de resultados, o que foi testado) |
| `data/` | planilhas em branco, dataset simulado de demonstração, banco SQLite (gerado) |

## Início rápido (Windows)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python -m pytest                      # testes de software
python backend\run.py                 # painel em http://localhost:8000
python simulator\simulator.py --scenario slow_rise   # em outro terminal
```

ESP32: abrir `firmware/` no VS Code + PlatformIO, criar `include/config.h`
(Wi-Fi, IP do notebook, distância de referência, limiares), Build, Upload.
Passo a passo completo: [`docs/03_execucao_windows.md`](docs/03_execucao_windows.md).

## Documentação

1. [Verificação técnica (fontes, pinos, protocolo, o que confirmar antes de energizar)](docs/01_verificacao_tecnica.md)
2. [Manual de montagem para iniciante](docs/02_manual_montagem.md) · [desenho das ligações HC-SR04](docs/ligacoes_hcsr04.svg) · [montagem na protoboard](docs/montagem_protoboard.svg) · [desenho A02YYUW](docs/ligacoes.svg)
3. [Instalação e execução no Windows + solução de problemas](docs/03_execucao_windows.md)
4. [Roteiro de demonstração de 5 minutos](docs/04_roteiro_demonstracao_5min.md)
5. [Roteiro de testes físicos](docs/05_roteiro_testes_fisicos.md) · planilhas em `data/`
6. [Modelo da seção "Resultados e discussão"](docs/06_modelo_resultados_discussao.md)
7. [O que foi testado e o que depende do hardware](docs/07_testado_vs_hardware.md)
8. [Levar para o notebook e apresentar](docs/08_notebook_e_apresentacao.md)
9. [IA no ESP32, pré-alerta e avisos (Telegram)](docs/09_ia_e_avisos.md) · [ligação do D19](docs/ligacao_d19_divisor.svg)
10. [Módulo de ML](ml/README.md)

## Conceitos-chave

- **Registro de tempo:** o ESP32 não tem relógio sincronizado. Ele envia
  `boot_session` (ID aleatório por inicialização), `seq` (contador) e
  `uptime_ms`. O backend grava `received_at`/`received_epoch` no momento do
  recebimento e ordena por `received_epoch, boot_session, seq`. Duplicatas
  (mesmo dispositivo + sessão + seq) são ignoradas.
- **Falha ≠ nível zero:** leitura sem eco (`timeout`), com medidas muito
  dispersas (`unstable`), sem quadro válido, com checksum inválido ou fora
  da faixa vira `quality != ok`, `level_cm = null` e estado **FAULT**
  (LEDs amarelo+vermelho piscando).
- **Estado do dispositivo × estado do servidor:** o backend reclassifica cada
  leitura com os próprios limiares (`backend/config.json` ou variáveis
  `NIVEL_*`) e guarda os dois estados.
- **Real × simulado:** campo `source` em cada leitura e em cada ensaio; o
  painel exibe um badge grande MODO REAL / MODO SIMULADO.

## Dependências

Python 3.10–3.12; pacotes fixados em `backend/requirements.txt`. Firmware:
`platform = espressif32@6.9.0`, framework Arduino, sem bibliotecas externas.
Painel: sem bibliotecas (funciona offline).
