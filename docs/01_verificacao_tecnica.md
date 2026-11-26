# 1. Verificação técnica antes da implementação

Este documento separa **(A) especificações confirmadas em documentação oficial**,
**(B) especificações lembradas da documentação oficial que NÃO puderam ser
reconferidas no ambiente em que o projeto foi gerado** e **(C) decisões de
projeto**. Antes de energizar, confira os itens (B) nos links indicados: eles
levam 10 minutos e evitam danificar a placa.

> Nota de transparência: durante a geração deste projeto, as páginas da DFRobot
> (`wiki.dfrobot.com` e `dfrobot.com`) não responderam às tentativas de
> acesso automatizado. As páginas da Espressif responderam. Por isso os dados
> do A02YYUW estão marcados como (B) e os do ESP32 como (A) quando lidos.

## 1.1 Fontes técnicas

| # | Fonte | Uso |
|---|---|---|
| F1 | DFRobot wiki – A02YYUW Waterproof Ultrasonic Sensor (SKU SEN0311): <https://wiki.dfrobot.com/_A02YYUW_Waterproof_Ultrasonic_Sensor_SKU_SEN0311> | fios, protocolo UART, faixa, modos de saída |
| F2 | DFRobot – página do produto SEN0311: <https://www.dfrobot.com/product-1935.html> | tabela de especificações |
| F3 | Espressif – ESP-IDF, GPIO & RTC GPIO (ESP32): <https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/gpio.html> | pinos somente-entrada, pinos do flash, JTAG |
| F4 | Espressif – ESP-IDF, UART (ESP32): <https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/uart.html> | 3 controladores UART, roteamento por GPIO matrix |
| F5 | Espressif – ESP32-DevKitC V4 User Guide: <https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html> | pinos 3V3/5V/GND, GPIO16/17 disponíveis no WROOM-32, alimentação |
| F6 | Espressif – ESP32 Series Datasheet (PDF): <https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf> | tensão de operação dos GPIOs, strapping pins, corrente por pino |
| F7 | Espressif – ESP32-WROOM-32 Datasheet (PDF): <https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32_datasheet_en.pdf> | pinagem do módulo |
| F8 | PlatformIO – board `esp32dev`: <https://docs.platformio.org/en/latest/boards/espressif32/esp32dev.html> | configuração do projeto |
| F10 | ElecFreaks – *Ultrasonic Ranging Module HC-SR04* (ficha técnica, PDF hospedado pela SparkFun): <https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf> | alimentação, alcance, ângulo, pulso de disparo, fórmula, intervalo entre medidas |
| F9 | Drivers USB-serial: Silicon Labs CP210x <https://www.silabs.com/developer-tools/usb-to-uart-bridge-vcp-drivers>; WCH CH340 <https://www.wch-ic.com/downloads/CH341SER_EXE.html> | porta COM no Windows |

## 1.2 Sensor A02YYUW (alternativo; ver manual 02, seção 2.14)

| Item | Valor | Status |
|---|---|---|
| Alimentação | 3,3 V a 5 V DC | (B) F1/F2 – **confirmar** |
| Corrente média | ≤ 8 mA | (B) F1/F2 |
| Interface | UART, **9600 bps, 8N1** | (B) F1 – **confirmar** |
| Quadro | 4 bytes: `0xFF`, `DATA_H`, `DATA_L`, `SUM` | (B) F1 – **confirmar** |
| Checksum | `SUM = (0xFF + DATA_H + DATA_L) & 0xFF` | (B) F1 – **confirmar** |
| Unidade | `distância_mm = DATA_H*256 + DATA_L` | (B) F1 |
| Faixa | 3 cm a 450 cm; **zona cega 0–3 cm** | (B) F1/F2 – **confirmar** |
| Resolução / precisão | 1 mm / ±(1 cm + 0,3 % × S) (S = distância) | (B) F2 – **confirmar** |
| Intervalo de saída | ~100 ms (tempo real) ou 100–300 ms (processado) | (B) F1 |
| Ângulo do feixe | ~60° | (B) F2 – **confirmar** (afeta a largura mínima do recipiente) |
| Proteção | IP67 (cápsula do sensor); a placa do circuito **não** é à prova d'água | (B) F2 |

### Fios (identificar pelo SINAL, não só pela cor)

| Sinal | Função | Cor usual (F1) | Status |
|---|---|---|---|
| VCC | alimentação | vermelho | (B) **confirmar no diagrama impresso/wiki** |
| GND | terra | preto | (B) |
| RX | **entrada** do sensor: seleciona o modo de saída | amarelo | (B) |
| TX | **saída** do sensor: dados UART | branco | (B) |

Modo de saída (F1, status B): com **RX em nível alto ou em aberto** o sensor
envia o valor *processado* (filtrado, a cada 100–300 ms); com **RX em nível
baixo** envia o valor *em tempo real* (a cada 100 ms). O firmware usa o modo
processado por padrão (`SENSOR_PROCESSED_MODE true`).

### O que conferir ANTES de energizar (checklist)

1. Abra F1 e confirme: tensão 3,3–5 V, 9600 bps, formato do quadro e checksum,
   cores dos fios. Se a tabela de cores da sua unidade for diferente (há lotes
   com conector diferente), siga a tabela da sua unidade.
2. **Nível lógico do TX do sensor.** A documentação informa saída UART TTL;
   alimentado em **3,3 V** o nível alto do TX fica em ≈3,3 V, compatível com
   o GPIO do ESP32. Para confirmar sem risco: alimente o sensor em 3V3 e GND,
   deixe TX (branco) **desconectado** do ESP32 e meça TX→GND com multímetro:
   deve ler ≈3,3 V em repouso (linha ociosa = nível alto). Se ler ≈5 V, **não
   conecte** ao GPIO; use um divisor resistivo (ex.: 1 kΩ série + 2 kΩ para
   GND) ou peça orientação ao professor.
3. Nunca alimente o sensor em 5 V enquanto o TX dele estiver ligado a um GPIO.
   Nesta bancada o sensor é alimentado pelo pino **3V3** da placa.
4. O pino RX do sensor é uma entrada; o ESP32 o aciona com 3,3 V (nível alto).
   Se preferir não usar o fio amarelo, deixe-o solto (equivale a nível alto
   segundo F1) e o modo processado é mantido.

## 1.2-A Sensor HC-SR04 (sensor usado na montagem atual)

A ficha F10 foi lida durante a adaptação do projeto, em 2026-11-18.

| Item | Valor | Status |
|---|---|---|
| Alimentação | **5 V DC**, cerca de 15 mA | (A) F10 |
| Pinos | Vcc, Trig, Echo, Gnd | (A) F10 e serigrafia do seu módulo |
| Disparo | pulso de nível alto de **≥ 10 µs** no Trig | (A) F10 |
| Funcionamento | 8 ciclos de ultrassom a 40 kHz; Echo fica em nível alto pelo tempo de ida e volta | (A) F10 |
| Fórmula | distância = tempo em nível alto × velocidade do som / 2 (µs/58 = cm) | (A) F10 |
| Alcance | 2 cm a 400 cm; precisão "pode chegar a 3 mm" | (A) F10 |
| Ângulo de medida | 15° | (A) F10 |
| Intervalo entre medidas | **> 60 ms** recomendado, para o eco antigo não ser lido como novo | (A) F10 |
| Nível do Echo | "TTL", ou seja, **5 V** quando alimentado em 5 V | (A) F10 – **incompatível com o GPIO de 3,3 V sem divisor** |
| Ordem de ligação | conectar o **GND primeiro** quando ligar com energia | (A) F10 |
| Superfície medida | ideal ≥ 0,5 m² e lisa; superfícies pequenas pioram a medida | (A) F10 – num recipiente de bancada isso não é atingido, então o erro precisa ser medido na calibração |
| Proteção contra água | **não** é à prova d'água | (C) placa e transdutores expostos; manter seco |
| Nível alto aceito no Trig | 3,3 V do ESP32 costuma ser aceito | (B) não consta em F10; **verificar** no primeiro teste |

### O que conferir ANTES de ligar o Echo ao ESP32 (checklist)

1. Os 4 pinos do módulo estão identificados pela serigrafia: Vcc, Trig, Echo,
   Gnd.
2. O Vcc do sensor vai ao trilho + ligado ao **VIN** e nada mais vai nesse
   trilho.
3. Os três resistores do divisor têm o mesmo valor, medido com multímetro ou
   lido pelas cores, entre 1 kΩ e 10 kΩ.
4. Com o USB ligado e o ponto do meio ainda **desconectado** do D19, o trilho +
   mede entre 4,5 V e 5,1 V em relação ao trilho −.
5. Só então desligue o USB, ligue o ponto do meio ao D19 e religue.

## 1.3 ESP32 DevKit (módulo ESP32-WROOM-32)

| Item | Valor | Status |
|---|---|---|
| Tensão dos GPIOs | **3,3 V**; os pinos **não** toleram 5 V | (A) F6 §eletrical characteristics (lido do datasheet pela equipe: **confira** a tabela "Recommended operating conditions") |
| UARTs | 3 controladores (UART0/1/2); qualquer GPIO pode ser roteado pela GPIO matrix | (A) F4 |
| UART0 | GPIO1 (TX) / GPIO3 (RX): usados pelo conversor USB-serial da placa (gravação/monitor) – **não usar** para o sensor | (A) F4, F5 |
| GPIO6–11 | ligados ao flash SPI do módulo – **não usar** | (A) F3, F5 |
| GPIO34–39 | somente entrada, sem pull-up/down – não servem para LED | (A) F3 |
| GPIO16/17 | disponíveis no WROOM-32 (no WROVER são do PSRAM) | (A) F5 |
| Strapping pins | GPIO0, 2, 5, 12, 15 influenciam o boot – evitados | (B) F6 "Boot configurations" – **confirmar** |
| Alimentação | USB (padrão) **ou** 5V/GND **ou** 3V3/GND – **somente uma** forma | (A) F5 |
| Pinos de alimentação | header J2: 3V3, 5V, GND; J3: GND | (A) F5 (DevKitC V4; placas genéricas podem variar – **olhe a serigrafia**) |

## 1.4 Decisões de projeto (C)

| Decisão | Escolha | Justificativa |
|---|---|---|
| HC-SR04: alimentação | pino **VIN** (5 V do USB) | F10 pede 5 V; VIN fornece ~4,5–4,8 V com USB |
| HC-SR04: Echo | **D19** através de divisor 3 resistores iguais (2/3 ⇒ ~3,3 V) | GPIO não tolera 5 V; o resistor de baixo deixa o pino em 0 V se o sensor se soltar ⇒ FALHA |
| HC-SR04: Trig | **D18** | saída comum, sem papel no boot |
| HC-SR04: leitura | 5 medidas espaçadas 60 ms; usa a **mediana**; < 3 ecos ⇒ `timeout`; diferença > 30 mm ⇒ `unstable` | F10 recomenda > 60 ms; a mediana descarta ecos isolados de parede; ambos os casos viram FALHA, nunca nível zero |
| HC-SR04: velocidade do som | 331,3 + 0,606 × T (m/s), T em `AIR_TEMP_C` | F10 usa 340 m/s fixo; compensar a temperatura reduz um erro de até ~2 % |
| A02YYUW: alimentação do sensor | pino **3V3** do DevKit | dentro da faixa 3,3–5 V; garante TX em 3,3 V; elimina risco de 5 V no GPIO |
| UART do sensor | UART2: **GPIO16 = RX** (recebe TX do sensor), **GPIO17 = TX** (vai ao RX do sensor) | livres no WROOM-32, não são strapping, sem conflito com USB/flash; muitas placas já os rotulam RX2/TX2 |
| LEDs | verde **GPIO25**, amarelo **GPIO26**, vermelho **GPIO27** | saídas comuns, não strapping, sem função no boot, vizinhos no header |
| Resistores | 330 Ω em série com cada LED | I ≈ (3,3 − ~2,0 V)/330 Ω ≈ 4 mA: brilho suficiente, corrente baixa para o GPIO |
| Aquisição | a cada 5 s. A02YYUW: janela de escuta de 400 ms, fica com o último quadro válido | sensor emite a cada 100–300 ms; 400 ms garante ≥1 quadro |
| Falha | 2 leituras consecutivas sem quadro válido ⇒ estado **FALHA** (LEDs amarelo+vermelho piscando); **nunca** vira nível 0 | requisito do projeto |
| Nível | `nivel_cm = (REF_DISTANCE_MM − distância_mm)/10`, REF medido pelo usuário | evita supor medidas do recipiente |

## 1.5 Compatibilidades que NÃO puderam ser confirmadas aqui

- HC-SR04: aceitação do pulso de 3,3 V no Trig pelo **seu** módulo (existem
  versões com chips diferentes). Mitigação: se `q=timeout` persistir com tudo
  ligado corretamente, veja a solução de problemas do manual 03.
- HC-SR04: comportamento do seu módulo alimentado por VIN (~4,7 V). F10 indica
  5 V. Mitigação: medir o trilho + e observar `q=` no monitor serial.

- Conteúdo integral de F1/F2 (páginas não acessíveis no momento da geração).
- Que o pino RX do sensor em aberto equivale a nível alto (F1). Mitigação:
  o firmware aciona o pino explicitamente.
- Nível exato do TX do sensor a 3,3 V (F1). Mitigação: medir com multímetro
  (item 2 da checklist) antes de ligar ao GPIO16.
- Pinagem física da **sua** placa DevKit (varia entre fabricantes). Mitigação:
  use a serigrafia (nomes impressos: 3V3, GND, D16/RX2, D17/TX2, D25, D26, D27).
