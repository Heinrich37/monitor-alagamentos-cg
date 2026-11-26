// =====================================================================
//  config.example.h  ->  COPIE este arquivo para  include/config.h
//  e edite os valores. O arquivo config.h está no .gitignore e NÃO deve
//  ser enviado para o repositório (contém a senha do Wi-Fi).
// =====================================================================
#pragma once

// ---------------------------------------------------------------------
// Sensor usado: SENSOR_HCSR04 (TRIG/ECHO) ou SENSOR_A02YYUW (UART).
// ---------------------------------------------------------------------
#define SENSOR_HCSR04   1
#define SENSOR_A02YYUW  2
#define SENSOR_TYPE     SENSOR_HCSR04

// ---------------------------------------------------------------------
// Wi-Fi (rede 2,4 GHz; o ESP32-WROOM-32 não conecta em 5 GHz)
// ---------------------------------------------------------------------
#define WIFI_SSID        "NOME_DA_REDE"
#define WIFI_PASSWORD    "SENHA_DA_REDE"

// ---------------------------------------------------------------------
// Backend (notebook na MESMA rede). Use o IP local do notebook, obtido
// com "ipconfig" no Windows. NUNCA use "localhost" ou 127.0.0.1 aqui:
// no ESP32 isso apontaria para o próprio ESP32, não para o notebook.
// ---------------------------------------------------------------------
#define BACKEND_HOST     "192.168.0.10"
#define BACKEND_PORT     8000

// ---------------------------------------------------------------------
// Identificação
// ---------------------------------------------------------------------
#define DEVICE_ID        "esp32-bancada-01"
// Identificador do ensaio enviado pelo firmware. Deixe "" para que o
// backend associe a leitura ao ensaio ativo criado pelo painel.
#define TRIAL_ID         ""

// ---------------------------------------------------------------------
// Geometria do recipiente (MEÇA no seu recipiente, em milímetros)
// REF_DISTANCE_MM = distância entre a face do sensor e o FUNDO do
// recipiente, com o recipiente vazio. Obtenha-a com a régua E confira com
// a leitura do próprio sensor (monitor serial) com o recipiente vazio.
// nível_cm = (REF_DISTANCE_MM - distância_medida_mm) / 10
// ---------------------------------------------------------------------
#define REF_DISTANCE_MM  300

// Faixa aceita da leitura, em mm. Leituras abaixo de MIN ou acima de MAX
// são tratadas como fora de faixa (qualidade "out_of_range").
//   HC-SR04 : alcance típico 20-4000 mm  -> MIN 20, MAX 4000
//   A02YYUW : zona cega ~30 mm, até 4500 -> MIN 30, MAX 4500 (confirmar no wiki)
// Na prática, mantenha a água a pelo menos 5 cm da face do sensor.
#define SENSOR_MIN_MM    20
#define SENSOR_MAX_MM    4000
// Tolerância: leitura maior que REF_DISTANCE_MM + esta margem é suspeita
// (o sensor estaria "vendo" além do fundo) e vira "out_of_range".
#define BELOW_FLOOR_TOLERANCE_MM  20

// ---------------------------------------------------------------------
// Limites de classificação (em cm de nível). Ajuste ao seu recipiente.
// ---------------------------------------------------------------------
#define LEVEL_ATTENTION_CM   8.0f
#define LEVEL_ALERT_CM       12.0f

// ---------------------------------------------------------------------
// Temporização
// ---------------------------------------------------------------------
#define SAMPLE_INTERVAL_MS       5000   // aquisição a cada 5 s
#define HTTP_TIMEOUT_MS          2000
#define WIFI_RETRY_INTERVAL_MS   10000
// Depois de N leituras consecutivas sem quadro válido, entra em FALHA.
#define FAULT_AFTER_N_BAD_READS  2

// ---------------------------------------------------------------------
// Pinos (veja docs/02_manual_montagem.md para a justificativa)
// ---------------------------------------------------------------------
// HC-SR04 (usados quando SENSOR_TYPE = SENSOR_HCSR04)
#define PIN_TRIG        18   // D18 -> Trig do HC-SR04 (3,3 V do ESP32 basta para disparar)
#define PIN_ECHO        19   // D19 <- Echo do HC-SR04 PELO DIVISOR DE TENSÃO (nunca 5 V direto)
// A02YYUW (usados quando SENSOR_TYPE = SENSOR_A02YYUW)
#define PIN_SENSOR_RX   16   // GPIO16 (RX2): recebe o TX (fio branco) do sensor
#define PIN_SENSOR_TX   17   // GPIO17 (TX2): vai ao RX (fio amarelo) do sensor
#define PIN_LED_GREEN   25
#define PIN_LED_YELLOW  26
#define PIN_LED_RED     27

// Modo de saída do sensor: true mantém o pino RX do sensor em nível ALTO
// (3,3 V) -> valor "processado" (filtrado). false mantém em BAIXO ->
// valor em tempo real (mais ruído). Se preferir não ligar o fio amarelo,
// deixe true e não conecte o fio: segundo a documentação, RX em aberto
// equivale a nível alto (CONFIRME no wiki do fabricante).
#define SENSOR_PROCESSED_MODE  true

// ---------------------------------------------------------------------
// HC-SR04: filtragem de cada leitura
// ---------------------------------------------------------------------
#define HCSR04_PINGS          5     // medidas por leitura (1 a 16); usa a mediana
#define HCSR04_PING_GAP_MS    60    // intervalo entre medidas (>= 60 ms recomendado)
#define HCSR04_MIN_VALID      3     // mínimo de ecos; menos = "timeout" (FALHA)
#define HCSR04_MAX_SPREAD_MM  30    // diferença máx. entre medidas; mais = "unstable" (FALHA)
#define AIR_TEMP_C            25.0f // temperatura do ar (°C) para a velocidade do som

// ---------------------------------------------------------------------
// Previsão no ESP32 e buzzer (firmware 1.2.0)
// ---------------------------------------------------------------------
// 1 = o ESP32 calcula sozinho a chance de atingir o ALERTA nos próximos
// 30 s (modelo de ml/export_c.py) e entra em PRÉ-ALERTA (vermelho pisca
// rápido). 0 = desliga a previsão e fica só a regra de limiar.
#define PREDICT_ENABLED   1
// Buzzer: deixe 0 até montar e conferir o buzzer (manual 02, seção 2.15).
#define BUZZER_ENABLED    0
#define PIN_BUZZER        33     // D33
#define BUZZER_FREQ_HZ    2000
