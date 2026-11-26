# 2. Manual de montagem para iniciante (ESP32 + HC-SR04)

> **Regra de ouro:** toda a montagem e qualquer alteração de fio é feita com o
> **cabo USB desconectado** do ESP32. Só conecte o USB depois de conferir tudo.

Desenho das ligações: [`ligacoes_hcsr04.svg`](ligacoes_hcsr04.svg) (esquema
elétrico) e [`montagem_protoboard.svg`](montagem_protoboard.svg) (como fica
nas protoboards, vista de cima). Abra no navegador. O desenho antigo, para o sensor A02YYUW, continua em
[`ligacoes.svg`](ligacoes.svg); veja a seção 2.14 se for usar esse sensor.

> **Atenção ao HC-SR04:** ele funciona em **5 V** e o pino **Echo devolve 5 V**.
> O ESP32 só aceita **3,3 V** nos GPIOs. Por isso o Echo passa por um
> **divisor de tensão** feito com 3 resistores iguais (seção 2.5). Nunca ligue
> o Echo direto no ESP32.

## 2.1 Lista final de materiais

| Qtd | Item | Observação |
|---|---|---|
| 1 | ESP32 DevKit de 30 pinos (ESP32-WROOM-32) | pinos marcados D18, D19, D25, D26, D27, VIN, GND, 3V3 |
| 1 | Sensor ultrassônico **HC-SR04** | 4 pinos: Vcc, Trig, Echo, Gnd |
| 2 | Protoboard 400 pontos | uma para o ESP32, outra para LEDs, divisor e sensor |
| ~12 | Jumpers macho-macho | |
| 1 | Cabo USB **de dados** micro-USB | cabos "só carga" não funcionam |
| 1 | LED verde 5 mm | NORMAL |
| 1 | LED amarelo 5 mm | ATENÇÃO |
| 1 | LED vermelho 5 mm | ALERTA |
| 3 | Resistor de **220 Ω a 1 kΩ** para os LEDs | 330 Ω é o ideal (laranja-laranja-marrom) |
| 3 | Resistores **iguais** de **1 kΩ a 10 kΩ** para o divisor do Echo | ver 2.5 |
| 1 | Recipiente plástico, de preferência transparente | ver 2.8 para o tamanho |
| 1 | Régua graduada (mm) | fixada na vertical, na parede interna do recipiente |
| 1 | Suporte para o sensor | régua ou tábua atravessada sobre a borda, com fita |
| 1 | Jarra para adicionar água | |
| 1 | Notebook Windows + rede Wi-Fi 2,4 GHz | ver manual 03 |
| 1 | Multímetro (recomendado) | para conferir o divisor antes de ligar ao GPIO |
| – | Fita, saco plástico ou filme PVC, toalha | proteção contra respingos |

**Não são usados neste projeto:** o Arduino Uno e os buzzers. Deixe o
Arduino fora da montagem e não ligue nenhum fio entre ele e o ESP32.

### Como descobrir o valor dos resistores

Leia as faixas coloridas a partir do lado oposto à faixa dourada. Os valores
mais comuns em kits:

| Cores (faixas 1-2-3) | Valor | Uso sugerido |
|---|---|---|
| vermelho-vermelho-marrom | 220 Ω | LED |
| laranja-laranja-marrom | 330 Ω | LED (ideal) |
| marrom-preto-vermelho | 1 kΩ | LED (fica mais fraco) ou divisor |
| vermelho-vermelho-vermelho | 2,2 kΩ | divisor |
| marrom-preto-laranja | 10 kΩ | divisor |

Na dúvida, meça com o multímetro na escala de resistência, com o resistor
fora da protoboard.

## 2.2 Tabela de ligações (origem → destino)

| # | Origem | Destino | Função |
|---|---|---|---|
| 1 | ESP32 **GND** | trilho **−** (azul) da protoboard | GND comum |
| 2 | ESP32 **VIN** | trilho **+** (vermelho) da protoboard | 5 V do USB para o sensor |
| 3 | HC-SR04 **Gnd** | trilho **−** | terra do sensor (ligar **primeiro**) |
| 4 | HC-SR04 **Vcc** | trilho **+** (5 V) | alimentação do sensor |
| 5 | ESP32 **D18** | HC-SR04 **Trig** | disparo (3,3 V basta) |
| 6 | HC-SR04 **Echo** | entrada do divisor (R1) | eco em 5 V |
| 7 | ponto do meio do divisor | ESP32 **D19** | eco reduzido para ~3,3 V |
| 8 | saída do divisor (R3) | trilho **−** | fecha o divisor |
| 9 | ESP32 **D25** | resistor → ânodo do LED **verde** | NORMAL |
| 10 | ESP32 **D26** | resistor → ânodo do LED **amarelo** | ATENÇÃO |
| 11 | ESP32 **D27** | resistor → ânodo do LED **vermelho** | ALERTA |
| 12 | cátodo de cada LED | trilho **−** | GND comum |
| 13 | ESP32 USB | notebook | alimentação, gravação e monitor serial |

**O trilho + leva 5 V.** Nada além do Vcc do HC-SR04 pode ser ligado nele.
Os LEDs são alimentados pelos GPIOs, não pelo trilho +.

O pino **VIN** desta placa recebe o 5 V do USB (com uma pequena queda de um
diodo, cerca de 4,5 a 4,8 V). Isso é suficiente para o HC-SR04. Confirme na
serigrafia da sua placa que o pino se chama VIN e fica ao lado de um GND.

## 2.3 GPIOs escolhidos e por quê

| GPIO | Uso | Motivo |
|---|---|---|
| 18 (D18) | Trig do sensor | saída comum, sem papel no boot, sem conflito com USB ou flash |
| 19 (D19) | Echo do sensor, via divisor | entrada comum, vizinha do D18, sem papel no boot |
| 25, 26, 27 | LEDs | saídas comuns, sem papel no boot, vizinhas no header |

Evitados: 0, 2, 5, 12, 15 (strapping de boot), 1 e 3 (USB-serial, marcados
TX0/RX0), 6–11 (flash, nem aparecem nesta placa), 34–39 e VP/VN (somente
entrada).

O pulso de disparo do ESP32 tem 3,3 V. O HC-SR04 aceita esse nível no Trig,
porque o limiar de nível alto da entrada fica abaixo disso na maioria dos
módulos. Se o sensor nunca responder, veja a solução de problemas no
manual 03.

## 2.4 Ligação de cada LED

```
GPIOxx ──[ 220–330 Ω ]──►|── GND
                       ânodo  cátodo
```
- **Ânodo (+)**: perna mais longa → recebe o resistor vindo do GPIO.
- **Cátodo (−)**: perna mais curta, lado chato da borda → vai ao GND.
- Ao ligar, os três LEDs piscam em sequência. Se um não acender, inverta-o:
  LED invertido não acende e não queima com 3,3 V e resistor.
- O resistor pode ficar em qualquer lado do LED; o importante é estar em série.

## 2.5 Divisor de tensão do Echo (obrigatório)

Use **três resistores iguais**, R1, R2 e R3, de 1 kΩ a 10 kΩ. Com valores
iguais, a tensão no meio fica em 2/3 da entrada, qualquer que seja o valor:

```
HC-SR04 Echo ──[ R1 ]──●──[ R2 ]──[ R3 ]── GND
                       │
                       └──────► ESP32 D19
```

Conta: 5 V × (R2 + R3) / (R1 + R2 + R3) = 5 V × 2/3 ≈ **3,3 V**.

- Com VIN a 4,7 V, o ponto do meio fica em cerca de 3,1 V, que o ESP32 lê
  como nível alto.
- Também funciona **1 kΩ em R1 e 2,2 kΩ no lugar de R2+R3**: 5 × 2,2/3,2 ≈
  3,4 V, ainda dentro do limite.
- Evite resistores abaixo de 1 kΩ no divisor: a corrente fica alta à toa.
- O resistor de baixo também mantém o D19 em 0 V se o sensor se soltar. Nesse
  caso o firmware não recebe eco e entra em **FALHA**, nunca em nível zero.

## 2.6 GND comum

Sensor, divisor, LEDs e ESP32 precisam compartilhar o **mesmo GND**. Sem isso o
pulso de eco não tem referência e as medidas ficam erradas. Use o trilho
marcado com **−** (linha azul) como "barra de GND".

Se usar as duas protoboards, ligue os trilhos − das duas com um jumper, ou
ligue o segundo pino GND do ESP32 ao trilho − da outra protoboard, como em
`montagem_protoboard.svg`. Os dois pinos GND da placa são o mesmo terra.

## 2.7 Acomodando o ESP32 nas protoboards

O DevKit de 30 pinos cobre quase toda a largura de uma protoboard. Faça assim:

1. Encoste as duas protoboards lado a lado; elas encaixam pelas laterais.
2. Coloque o ESP32 "a cavalo", com uma fileira de pinos em cada protoboard e
   o conector USB virado para fora.
3. Pressione por igual até o fundo. Cada pino fica com furos livres ao lado
   para os jumpers.
4. Use a área livre de uma das protoboards para os LEDs, o divisor e o
   HC-SR04. Os pinos do HC-SR04 podem entrar direto na protoboard, com a face
   do sensor para fora, ou ser ligados por jumpers até o suporte.

## 2.8 Fixação e orientação do sensor

- O sensor fica **acima da água**, com os dois "olhos" apontando
  **perpendicularmente para baixo**. Inclinação faz o eco bater na parede.
- Fixe-o no centro do recipiente, preso a uma régua ou tábua atravessada
  sobre a borda. Ele não pode balançar durante o ensaio.
- Se o sensor estiver longe da protoboard, ligue-o com 4 jumpers emendados ou
  com jumpers macho-fêmea. Mantenha a mesma ordem: Vcc, Trig, Echo, Gnd.
- **O HC-SR04 não é à prova d'água.** Mantenha-o seco e longe de respingos.
  Vapor de água quente condensa nos transdutores: use água em temperatura
  ambiente.
- A distância de referência (face do sensor → fundo) é medida uma vez e
  colocada em `REF_DISTANCE_MM`. Não mexa no sensor depois disso.

### Paredes do recipiente

O fabricante indica um ângulo de medida de 15°. Na prática o cone pega mais
que isso, e paredes próximas geram ecos falsos.

- Regra prática: a largura livre em volta do eixo do sensor deve ser pelo
  menos **metade** da distância sensor→fundo. Ex.: sensor a 30 cm do fundo ⇒
  recipiente com pelo menos 15 cm de largura. Quanto maior, melhor.
- Centralize o sensor e afaste-o das paredes e da régua.
- Se as leituras saltarem ou ficarem menores que o esperado, baixe o sensor
  ou use um recipiente mais largo, e documente o erro na calibração.

## 2.9 Distância mínima sensor ↔ nível máximo da água

O HC-SR04 mede a partir de 2 cm, mas perto disso as medidas pioram. Deixe o
nível máximo de água a **≥ 5 cm** da face do sensor:

```
REF_DISTANCE_MM  ≥  nível_máximo_desejado_cm × 10  +  50 mm
```

Exemplo: para chegar a 15 cm de água, o sensor fica a ≥ 200 mm do fundo.

## 2.10 Proteção contra respingos

- Notebook a ≥ 50 cm do recipiente, nunca abaixo da linha da borda.
- Protoboards sobre uma bandeja, fora do raio de respingo. Cubra com saco
  plástico ou filme PVC, deixando o USB livre.
- Adicione água **devagar, pela parede** do recipiente, com a jarra.
- Toalha por baixo de tudo. Se cair água na placa ou no sensor, desconecte o
  USB na hora e deixe secar 24 h antes de religar.

## 2.11 Procedimento de montagem (energia desligada)

1. USB desconectado. Encaixe o ESP32 nas protoboards (2.7).
2. Ligue **GND** do ESP32 ao trilho − e **VIN** ao trilho +.
3. Monte os 3 LEDs com resistores (2.4), cátodos no trilho −, e ligue
   D25, D26 e D27.
4. Monte o divisor R1-R2-R3 (2.5), com R3 indo ao trilho −.
5. **Ainda não ligue o ponto do meio ao D19.**
6. Ligue o HC-SR04: **Gnd primeiro** (o fabricante pede isso), depois Vcc ao
   trilho +, Trig ao D18 e Echo à entrada do divisor (R1).
7. Confira a tabela 2.2 item por item. Procure em especial qualquer fio do
   trilho + indo a um GPIO: isso não pode existir.
8. Conecte o USB. Com o multímetro, meça entre trilho + e trilho −: esperado
   de 4,5 a 5,1 V. Meça o ponto do meio do divisor em relação ao GND: deve
   ficar perto de 0 V. Ele só sobe durante o eco, rápido demais para o
   multímetro.
9. Desconecte o USB e ligue o ponto do meio do divisor ao **D19**.
10. Conecte o USB. Os 3 LEDs piscam em sequência e o monitor serial mostra
    `sensor=HC-SR04`.

## 2.12 Medidas que VOCÊ precisa informar

| Medida | Onde colocar | Como obter |
|---|---|---|
| Distância face do sensor → fundo (mm) | `REF_DISTANCE_MM` em `firmware/include/config.h` | régua, com o recipiente vazio; confirme com a leitura do monitor serial (dist=… mm) |
| Nível de ATENÇÃO (cm) | `LEVEL_ATTENTION_CM` (firmware) e `attention_cm` (backend/config.json) | escolha conforme a altura útil (ex.: 50 % do máximo) |
| Nível de ALERTA (cm) | `LEVEL_ALERT_CM` e `alert_cm` | ex.: 75 % do máximo; deve respeitar 2.9 |
| Altura máxima de água que pretende usar (cm) | planejamento do ensaio | limitada por 2.9 |
| Largura do recipiente (cm) | observação no roteiro de testes | ver 2.8 |
| Temperatura do ar (°C) | `AIR_TEMP_C` | termômetro ou previsão do tempo; 5 °C de erro muda a medida em menos de 1 % |

Mantenha os limiares do firmware e do backend iguais, a menos que queira
demonstrar justamente a diferença entre estado do dispositivo e do servidor.

## 2.13 Calibração com régua (mínimo 5 alturas)

Objetivo: medir o erro do sistema no seu recipiente, não ajustar o sensor.

1. Recipiente vazio, sensor fixo. Anote a leitura `dist` do monitor serial
   (média de 5 leituras): esse é o `REF_DISTANCE_MM` real. Grave no firmware.
2. Escolha **≥ 5 alturas** conhecidas e espaçadas (ex.: 2, 5, 8, 11, 14 cm).
3. Para cada altura: adicione água até a marca da régua, olhando no nível dos
   olhos pela parede transparente. Espere a superfície acalmar (~20 s) e anote
   **5 leituras consecutivas** de `nivel` do monitor serial ou do painel.
4. Preencha `data/planilha_calibracao.csv` (altura de referência, 5 leituras).
5. Rode `python tests/analisar_resultados_fisicos.py --calibracao data/planilha_calibracao.csv`
   para obter média, desvio padrão (repetibilidade), erro por altura, erro
   médio absoluto (MAE) e o gráfico medido × referência.
6. Se o erro for sistemático (sempre +X mm), ajuste `REF_DISTANCE_MM` por esse
   valor e repita. Se o erro variar com a altura, documente-o: provável eco de
   parede ou sensor inclinado.

## 2.14 Se usar o sensor A02YYUW em vez do HC-SR04

O firmware também suporta o A02YYUW (UART, à prova d'água). Nesse caso:

1. Em `config.h`, troque para `#define SENSOR_TYPE SENSOR_A02YYUW`, com
   `SENSOR_MIN_MM 30` e `SENSOR_MAX_MM 4500`.
2. Alimente o sensor pelo **3V3** do ESP32, não pelo VIN.
3. Ligue TX do sensor (branco) ao **GPIO16** e RX do sensor (amarelo) ao
   **GPIO17**. Não há divisor de tensão.
4. Siga o desenho [`ligacoes.svg`](ligacoes.svg) e a checklist de
   `01_verificacao_tecnica.md`, seção 1.2.

## 2.15 Buzzer (opcional, firmware 1.2.0)

O buzzer toca no **pré-alerta** (bipe curto a cada 3 s) e no **alerta** (bipe a
cada 1 s). Ele vem **desligado** no firmware (`BUZZER_ENABLED 0`). Só ative
depois de montar e conferir.

**Qual buzzer é o seu?** Olhe embaixo dele:
- fundo **fechado** (lacrado, às vezes com adesivo) e perna + mais longa:
  **ativo** (toca sozinho com tensão contínua);
- fundo **aberto**, mostrando a placa verde: **passivo** (precisa de onda).

O firmware manda uma onda de 2 kHz, que faz os dois tipos tocarem.

**Ligação (USB desconectado):**

```
D33 ──[ 330 Ω ]── perna + (longa) do buzzer
                  perna − (curta) do buzzer ── trilho − (GND)
```

- O resistor de 330 Ω limita a corrente do pino do ESP32 (cerca de 10 mA). O
  som fica mais baixo que direto, mas o pino fica protegido. **Não** ligue o
  buzzer sem resistor num GPIO: buzzers magnéticos puxam mais corrente do que
  o pino aguenta.
- **Nada do buzzer vai no trilho +**.
- Se o som ficar baixo demais, o certo é usar um transistor (ex.: BC547 com
  resistor de 1 kΩ na base). Peça ajuda ao professor antes.

Depois de ligar, no `include/config.h` troque para `#define BUZZER_ENABLED 1`
e grave de novo. Na inicialização ele dá um bipe curto de teste.
