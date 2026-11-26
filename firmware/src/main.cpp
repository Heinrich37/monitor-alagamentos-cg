// =====================================================================
//  Monitor de nível de água - bancada (ESP32 + HC-SR04 ou A02YYUW + 3 LEDs)
//  Framework Arduino / PlatformIO
//
//  O sensor é escolhido em include/config.h (SENSOR_TYPE):
//   - SENSOR_HCSR04 : HC-SR04 (TRIG/ECHO). Faz HCSR04_PINGS medidas, usa a
//                     MEDIANA e rejeita conjunto sem eco ou muito disperso.
//   - SENSOR_A02YYUW: A02YYUW (UART 9600). Fica com o último quadro válido
//                     (checksum ok); quadros inválidos são descartados.
//
//  Fluxo a cada SAMPLE_INTERVAL_MS:
//   1. Lê o sensor (ver acima).
//   2. Converte distância -> nível (cm) e verifica a faixa.
//   3. Calcula a velocidade de subida (cm/min) com o tempo real entre as
//      duas últimas leituras VÁLIDAS.
//   4. Classifica (NORMAL / ATTENTION / ALERT / FAULT) e acende os LEDs.
//   5. PREVISÃO NO PRÓPRIO ESP32 (lib/Predictor): probabilidade de atingir o
//      ALERTA nos próximos 30 s (modelo exportado por ml/export_c.py) e
//      tempo estimado pela tendência. Probabilidade >= limiar = PRÉ-ALERTA:
//      LED vermelho pisca rápido junto com o LED do estado (e buzzer, se
//      habilitado). Funciona sem notebook e sem internet.
//   6. Envia JSON ao backend por HTTP (se houver Wi-Fi). Falha de envio
//      NÃO interrompe a medição nem a sinalização local.
//   7. Escreve o MESMO JSON no cabo USB (linha "@JSON {...}"), com as
//      medidas brutas do sensor. O programa backend/serial_bridge.py lê essa
//      linha e entrega ao backend: o painel funciona mesmo sem Wi-Fi.
//
//  A reconexão Wi-Fi é não bloqueante: o loop continua medindo e
//  sinalizando enquanto a placa tenta reconectar.
// =====================================================================
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "A02Parser.h"
#include "LevelLogic.h"
#include "HcSr04Logic.h"
#include "Predictor.h"

#if __has_include("config.h")
#include "config.h"
#else
#error "Copie include/config.example.h para include/config.h e preencha as configuracoes."
#endif

#ifndef SENSOR_HCSR04
#define SENSOR_HCSR04  1
#define SENSOR_A02YYUW 2
#endif
#ifndef SENSOR_TYPE
#define SENSOR_TYPE SENSOR_A02YYUW   // config.h antigo (sem SENSOR_TYPE)
#endif
#if SENSOR_TYPE == SENSOR_HCSR04
  #if !defined(PIN_TRIG) || !defined(PIN_ECHO) || !defined(HCSR04_PINGS)
  #error "config.h desatualizado: copie as secoes do HC-SR04 de config.example.h"
  #endif
  #if HCSR04_PINGS < 1 || HCSR04_PINGS > 16
  #error "HCSR04_PINGS deve estar entre 1 e 16"
  #endif
#endif

// Valores padrão para quem tem um config.h de versão anterior.
#ifndef PREDICT_ENABLED
#define PREDICT_ENABLED 1        // previsão no ESP32 (pré-alerta)
#endif
#ifndef BUZZER_ENABLED
#define BUZZER_ENABLED 0         // 0 = sem buzzer (padrão seguro até montar)
#endif
#ifndef PIN_BUZZER
#define PIN_BUZZER 33            // D33
#endif
#ifndef BUZZER_FREQ_HZ
#define BUZZER_FREQ_HZ 2000
#endif
#define BUZZER_LEDC_CHANNEL 4

static const char* FIRMWARE_VERSION = "1.3.0";

// ------------------------------------------------------------------
// Estado global
// ------------------------------------------------------------------
#if SENSOR_TYPE == SENSOR_A02YYUW
HardwareSerial SensorSerial(2);          // UART2
a02::StreamParser parser;
static const char* SENSOR_NAME = "A02YYUW";
#else
static const char* SENSOR_NAME = "HC-SR04";
#endif

static const lvl::Config LEVEL_CFG = {
    REF_DISTANCE_MM, SENSOR_MIN_MM, SENSOR_MAX_MM, BELOW_FLOOR_TOLERANCE_MM,
    LEVEL_ATTENTION_CM, LEVEL_ALERT_CM
};

uint32_t g_bootSession = 0;        // identifica esta inicialização
uint32_t g_seq = 0;                // sequência da leitura nesta sessão
uint32_t g_lastSampleMs = 0;
uint32_t g_lastWifiAttemptMs = 0;

bool     g_havePrevValid = false;  // já existe leitura válida anterior?
float    g_prevLevelCm = 0.0f;
uint32_t g_prevValidMs = 0;
uint8_t  g_consecutiveBad = 0;
lvl::State g_state = lvl::State::Fault;   // até a 1ª leitura válida, FALHA

pred::History g_hist;              // últimas leituras (para a previsão)
pred::Result  g_pred;              // previsão da leitura mais recente
bool          g_prealert = false;  // pré-alerta ativo (só em NORMAL/ATENÇÃO)

// Medidas brutas da última leitura (mm; 0 = sem eco). Vão no JSON para o
// painel mostrar "o que o sensor viu" antes da mediana.
uint16_t g_pings[16] = {0};
uint8_t  g_nPings = 0;

// ------------------------------------------------------------------
// LEDs
// ------------------------------------------------------------------
void setLeds(lvl::State s) {
    digitalWrite(PIN_LED_GREEN,  s == lvl::State::Normal    ? HIGH : LOW);
    digitalWrite(PIN_LED_YELLOW, s == lvl::State::Attention ? HIGH : LOW);
    digitalWrite(PIN_LED_RED,    s == lvl::State::Alert     ? HIGH : LOW);
    // FALHA: vermelho e amarelo piscando juntos (ver blinkFaultLeds)
}

void buzzer(bool on) {
#if BUZZER_ENABLED
    ledcWrite(BUZZER_LEDC_CHANNEL, on ? 128 : 0);   // onda quadrada 50 %
#else
    (void)on;
#endif
}

// Chamada a cada volta do loop. Padrões (diferentes entre si de propósito):
//   FALHA      : vermelho + amarelo piscando juntos (0,5 s), buzzer mudo
//   PRÉ-ALERTA : LED do estado aceso + vermelho piscando rápido (0,25 s),
//                buzzer: bipe curto a cada 3 s
//   ALERTA     : vermelho aceso, buzzer: bipe de 0,3 s a cada 1 s
// Observação: durante a leitura do sensor (~0,3 s) e um envio HTTP lento o
// loop fica ocupado e o pisca atrasa um pouco; a medição não é afetada.
void updateSignals() {
    const uint32_t now = millis();
    static uint32_t lastBlink = 0;
    static bool on = false;
    if (g_state == lvl::State::Fault) {
        if (now - lastBlink >= 500) {
            lastBlink = now; on = !on;
            digitalWrite(PIN_LED_GREEN, LOW);
            digitalWrite(PIN_LED_YELLOW, on ? HIGH : LOW);
            digitalWrite(PIN_LED_RED,    on ? HIGH : LOW);
        }
        buzzer(false);
        return;
    }
    if (g_prealert) {
        if (now - lastBlink >= 250) {
            lastBlink = now; on = !on;
            digitalWrite(PIN_LED_RED, on ? HIGH : LOW);
        }
        buzzer(now % 3000 < 100);
        return;
    }
    buzzer(g_state == lvl::State::Alert && (now % 1000) < 300);
}

// ------------------------------------------------------------------
// Wi-Fi não bloqueante
// ------------------------------------------------------------------
void wifiMaintain() {
    if (WiFi.status() == WL_CONNECTED) return;
    uint32_t now = millis();
    if (now - g_lastWifiAttemptMs < WIFI_RETRY_INTERVAL_MS && g_lastWifiAttemptMs != 0) return;
    g_lastWifiAttemptMs = now;
    Serial.printf("[wifi] conectando a \"%s\"...\n", WIFI_SSID);
    WiFi.disconnect(true);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

// ------------------------------------------------------------------
// Leitura do sensor. 'quality' já vem definida quando não há medida;
// com medida (valid=true) a faixa é verificada depois, no loop.
// frames_ok/frames_bad: A02YYUW = quadros bons/ruins;
//                       HC-SR04 = ecos recebidos/ausentes.
// ------------------------------------------------------------------
struct SensorRead {
    bool valid = false;
    uint16_t distance_mm = 0;
    uint16_t frames_ok = 0;
    uint16_t frames_bad = 0;
    lvl::Quality quality = lvl::Quality::NoFrame;
};

#if SENSOR_TYPE == SENSOR_A02YYUW
// Lê a UART por uma janela curta e devolve o ÚLTIMO quadro válido.
SensorRead readSensor() {
    const uint32_t windowMs = 400;   // o sensor emite ~1 quadro a cada 100-300 ms
    SensorRead r;
    // descarta bytes antigos acumulados no buffer entre amostras
    while (SensorSerial.available()) SensorSerial.read();
    parser.reset();
    uint32_t start = millis();
    while (millis() - start < windowMs) {
        while (SensorSerial.available()) {
            a02::Frame f = parser.feed(static_cast<uint8_t>(SensorSerial.read()));
            if (f.status == a02::FrameStatus::Ok) {
                r.valid = true;
                r.distance_mm = f.distance_mm;
                r.frames_ok++;
            } else if (f.status == a02::FrameStatus::BadChecksum ||
                       f.status == a02::FrameStatus::BadHeader) {
                r.frames_bad++;
            }
        }
        delay(5);
    }
    if (r.valid) r.quality = lvl::Quality::Ok;
    else r.quality = (r.frames_bad > 0) ? lvl::Quality::BadChecksum : lvl::Quality::NoFrame;
    return r;
}
#else
// Dispara HCSR04_PINGS medidas espaçadas e resume pela mediana.
SensorRead readSensor() {
    SensorRead r;
    uint16_t mm[HCSR04_PINGS];
    const uint32_t timeoutUs = hcsr04::echoTimeoutUs(SENSOR_MAX_MM, AIR_TEMP_C);
    for (uint8_t i = 0; i < HCSR04_PINGS; ++i) {
        digitalWrite(PIN_TRIG, LOW);
        delayMicroseconds(4);
        digitalWrite(PIN_TRIG, HIGH);
        delayMicroseconds(10);                              // pulso de disparo >= 10 us
        digitalWrite(PIN_TRIG, LOW);
        uint32_t us = pulseIn(PIN_ECHO, HIGH, timeoutUs);   // 0 = sem eco
        mm[i] = hcsr04::echoUsToMm(us, AIR_TEMP_C);
        if (i + 1 < HCSR04_PINGS) delay(HCSR04_PING_GAP_MS);   // evita eco residual
    }
    for (uint8_t i = 0; i < HCSR04_PINGS; ++i) g_pings[i] = mm[i];
    g_nPings = HCSR04_PINGS;
    hcsr04::Summary sm = hcsr04::summarize(mm, HCSR04_PINGS, HCSR04_MIN_VALID, HCSR04_MAX_SPREAD_MM);
    r.frames_ok = sm.valid;
    r.frames_bad = sm.missing;
    r.quality = sm.quality;
    r.valid = (sm.quality == lvl::Quality::Ok);
    r.distance_mm = sm.distance_mm;
    if (sm.quality == lvl::Quality::Unstable) {
        Serial.printf("[sensor] medidas dispersas (%u mm de diferenca): leitura descartada\n",
                      (unsigned)sm.spread_mm);
    }
    return r;
}
#endif

// ------------------------------------------------------------------
// Envio HTTP (JSON montado manualmente para evitar dependências)
// ------------------------------------------------------------------
bool sendReading(const char* quality, lvl::State state, bool hasLevel,
                 uint16_t distance_mm, float level_cm, bool hasRate, float rate_cm_min,
                 uint16_t frames_ok, uint16_t frames_bad, const pred::Result& pr, bool prealert) {
    char url[96];
    snprintf(url, sizeof(url), "http://%s:%d/api/readings", BACKEND_HOST, BACKEND_PORT);

    char distStr[16], levelStr[16], rateStr[16];
    if (hasLevel) { snprintf(distStr, sizeof(distStr), "%u", distance_mm);
                    snprintf(levelStr, sizeof(levelStr), "%.1f", level_cm); }
    else          { strcpy(distStr, "null"); strcpy(levelStr, "null"); }
    if (hasRate)  snprintf(rateStr, sizeof(rateStr), "%.2f", rate_cm_min);
    else          strcpy(rateStr, "null");
    // Previsão: só vai quando existiu nesta leitura (falha => null, nunca 0)
    char probStr[16], etaStr[16];
    if (pr.available) snprintf(probStr, sizeof(probStr), "%.3f", pr.probability);
    else              strcpy(probStr, "null");
    if (pr.available && pr.eta_s >= 0) snprintf(etaStr, sizeof(etaStr), "%.0f", pr.eta_s);
    else                               strcpy(etaStr, "null");

    char pingsStr[96];
    if (g_nPings == 0) strcpy(pingsStr, "null");
    else {
        size_t k = 0;
        pingsStr[k++] = '[';
        for (uint8_t i = 0; i < g_nPings && k < sizeof(pingsStr) - 8; ++i)
            k += snprintf(pingsStr + k, sizeof(pingsStr) - k, i ? ",%u" : "%u", g_pings[i]);
        pingsStr[k++] = ']';
        pingsStr[k] = 0;
    }

    char body[768];
    snprintf(body, sizeof(body),
        "{\"device_id\":\"%s\",\"boot_session\":\"%08lx\",\"trial_id\":%s%s%s,"
        "\"seq\":%lu,\"uptime_ms\":%lu,\"distance_mm\":%s,\"level_cm\":%s,"
        "\"rate_cm_min\":%s,\"quality\":\"%s\",\"device_state\":\"%s\","
        "\"source\":\"real\",\"firmware\":\"%s\",\"ref_distance_mm\":%u,"
        "\"attention_cm\":%.1f,\"alert_cm\":%.1f,\"frames_ok\":%u,\"frames_bad\":%u,"
        "\"rssi\":%d,\"device_prob\":%s,\"prealert\":%s,\"eta_s\":%s,\"pings_mm\":%s}",
        DEVICE_ID, (unsigned long)g_bootSession,
        (TRIAL_ID[0] ? "\"" : ""), (TRIAL_ID[0] ? TRIAL_ID : "null"), (TRIAL_ID[0] ? "\"" : ""),
        (unsigned long)g_seq, (unsigned long)millis(), distStr, levelStr, rateStr,
        quality, lvl::stateName(state), FIRMWARE_VERSION, (unsigned)REF_DISTANCE_MM,
        LEVEL_ATTENTION_CM, LEVEL_ALERT_CM, frames_ok, frames_bad,
        WiFi.status() == WL_CONNECTED ? (int)WiFi.RSSI() : 0,
        probStr, prealert ? "true" : "false", etaStr, pingsStr);

    // Cópia pelo cabo USB (lida por backend/serial_bridge.py)
    Serial.print("@JSON ");
    Serial.println(body);

    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("[http] sem Wi-Fi: leitura enviada so pelo USB (sinalizacao local continua)");
        return false;
    }

    HTTPClient http;
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.setConnectTimeout(HTTP_TIMEOUT_MS);
    if (!http.begin(url)) { Serial.println("[http] begin falhou"); return false; }
    http.addHeader("Content-Type", "application/json");
    int code = http.POST((uint8_t*)body, strlen(body));
    if (code > 0) {
        Serial.printf("[http] POST %s -> %d\n", url, code);
        if (code != 200 && code != 201) Serial.println(http.getString());
    } else {
        Serial.printf("[http] erro: %s\n", HTTPClient::errorToString(code).c_str());
    }
    http.end();
    return code == 200 || code == 201;
}

// ------------------------------------------------------------------
void setup() {
    Serial.begin(115200);
    delay(200);
    pinMode(PIN_LED_GREEN, OUTPUT);
    pinMode(PIN_LED_YELLOW, OUTPUT);
    pinMode(PIN_LED_RED, OUTPUT);
    // Teste rápido dos LEDs na inicialização
    digitalWrite(PIN_LED_GREEN, HIGH); delay(200); digitalWrite(PIN_LED_GREEN, LOW);
    digitalWrite(PIN_LED_YELLOW, HIGH); delay(200); digitalWrite(PIN_LED_YELLOW, LOW);
    digitalWrite(PIN_LED_RED, HIGH); delay(200); digitalWrite(PIN_LED_RED, LOW);
#if BUZZER_ENABLED
    ledcSetup(BUZZER_LEDC_CHANNEL, BUZZER_FREQ_HZ, 8);
    ledcAttachPin(PIN_BUZZER, BUZZER_LEDC_CHANNEL);
    buzzer(true); delay(80); buzzer(false);           // bipe curto de teste
#endif

#if SENSOR_TYPE == SENSOR_HCSR04
    pinMode(PIN_TRIG, OUTPUT);
    digitalWrite(PIN_TRIG, LOW);
    // ECHO chega pelo divisor de tensão; o resistor de baixo puxa para GND,
    // então sensor desconectado = sem eco = FALHA (nunca nível zero).
    pinMode(PIN_ECHO, INPUT);
#else
    // Seleção do modo de saída do sensor pelo pino RX dele (fio amarelo)
    pinMode(PIN_SENSOR_TX, OUTPUT);
    digitalWrite(PIN_SENSOR_TX, SENSOR_PROCESSED_MODE ? HIGH : LOW);

    // UART2: 9600 8N1 (A02YYUW). RX = GPIO16, TX = GPIO17.
    SensorSerial.begin(9600, SERIAL_8N1, PIN_SENSOR_RX, PIN_SENSOR_TX);
    // Observação: ao iniciar a UART, o pino TX passa a ser controlado pela
    // UART (fica em nível alto quando ocioso = modo processado). Se quiser o
    // modo tempo real, não use a UART no TX: comente a linha acima e use
    // SensorSerial.begin(9600, SERIAL_8N1, PIN_SENSOR_RX, -1) mantendo o
    // digitalWrite LOW no pino.
#endif

    // Sessão de inicialização: identifica unicamente este boot.
    g_bootSession = esp_random();

    Serial.println();
    Serial.println("==============================================");
    Serial.printf("Monitor de nivel - firmware %s\n", FIRMWARE_VERSION);
    Serial.printf("device_id=%s boot_session=%08lx sensor=%s\n", DEVICE_ID,
                  (unsigned long)g_bootSession, SENSOR_NAME);
    Serial.printf("ref_distance=%u mm  atencao=%.1f cm  alerta=%.1f cm  intervalo=%lu ms\n",
                  (unsigned)REF_DISTANCE_MM, LEVEL_ATTENTION_CM, LEVEL_ALERT_CM,
                  (unsigned long)SAMPLE_INTERVAL_MS);
    Serial.printf("backend=http://%s:%d/api/readings\n", BACKEND_HOST, BACKEND_PORT);
#if PREDICT_ENABLED
    Serial.printf("previsao no ESP32: ATIVA (horizonte %.0f s, limiar %.2f)\n",
                  pred::MODEL_HORIZON_S, pred::MODEL_THRESHOLD);
    Serial.printf("modelo: %s\n", pred::MODEL_INFO);
#else
    Serial.println("previsao no ESP32: desativada (PREDICT_ENABLED 0)");
#endif
    Serial.printf("buzzer: %s\n", BUZZER_ENABLED ? "ativo" : "desativado");
    Serial.println("==============================================");

    wifiMaintain();
    g_lastSampleMs = millis() - SAMPLE_INTERVAL_MS;   // mede logo no 1º loop
}

// ------------------------------------------------------------------
void loop() {
    wifiMaintain();

    static bool wasConnected = false;
    bool connected = (WiFi.status() == WL_CONNECTED);
    if (connected && !wasConnected) {
        Serial.printf("[wifi] conectado. IP do ESP32: %s  RSSI=%d dBm\n",
                      WiFi.localIP().toString().c_str(), WiFi.RSSI());
    } else if (!connected && wasConnected) {
        Serial.println("[wifi] conexao perdida; tentando reconectar em segundo plano");
    }
    wasConnected = connected;

    updateSignals();

    uint32_t now = millis();
    if (now - g_lastSampleMs < SAMPLE_INTERVAL_MS) { delay(10); return; }
    g_lastSampleMs = now;
    g_seq++;

    // 1. leitura
    SensorRead sr = readSensor();

    // 2. qualidade (a faixa só é verificada quando há medida)
    lvl::Quality q = sr.valid ? lvl::checkRange(sr.distance_mm, LEVEL_CFG) : sr.quality;

    bool hasLevel = (q == lvl::Quality::Ok);
    float level_cm = 0.0f;
    bool hasRate = false;
    float rate = 0.0f;

    if (hasLevel) {
        level_cm = lvl::levelCm(sr.distance_mm, LEVEL_CFG);
        // 3. velocidade com tempo real entre leituras válidas
        if (g_havePrevValid) {
            uint32_t dt = now - g_prevValidMs;
            rate = lvl::riseRateCmPerMin(g_prevLevelCm, level_cm, dt);
            hasRate = true;
        }
        g_prevLevelCm = level_cm;
        g_prevValidMs = now;
        g_havePrevValid = true;
        g_consecutiveBad = 0;
        g_state = lvl::classify(level_cm, LEVEL_CFG);
        setLeds(g_state);
    } else {
        if (g_consecutiveBad < 255) g_consecutiveBad++;
        if (g_consecutiveBad >= FAULT_AFTER_N_BAD_READS || !g_havePrevValid) {
            g_state = lvl::State::Fault;   // falha explícita, nunca "nível zero"
        }
        // Com 1 leitura ruim isolada mantém o último estado (anti-ruído),
        // mas a leitura é registrada com a qualidade real.
    }

    // 3b. previsão (só com leitura válida; falha => sem previsão)
    const float t_s = now / 1000.0f;
    g_hist.push(t_s, hasLevel, level_cm);
    g_pred = pred::Result();
#if PREDICT_ENABLED
    if (hasLevel) g_pred = pred::predict(g_hist, t_s, LEVEL_ALERT_CM);
#endif
    const bool wasPrealert = g_prealert;
    g_prealert = g_pred.prealert &&
                 (g_state == lvl::State::Normal || g_state == lvl::State::Attention);
    if (wasPrealert && !g_prealert && g_state != lvl::State::Fault) setLeds(g_state);

    // 4. diagnóstico serial
    char distTxt[12], levelTxt[12], rateTxt[12], probTxt[12], etaTxt[12];
    if (sr.valid) snprintf(distTxt, sizeof(distTxt), "%u", sr.distance_mm); else strcpy(distTxt, "--");
    if (hasLevel) snprintf(levelTxt, sizeof(levelTxt), "%.1f", level_cm);  else strcpy(levelTxt, "--");
    if (hasRate)  snprintf(rateTxt, sizeof(rateTxt), "%.2f", rate);        else strcpy(rateTxt, "--");
    if (g_pred.available) snprintf(probTxt, sizeof(probTxt), "%.2f", g_pred.probability);
    else strcpy(probTxt, "--");
    if (g_pred.available && g_pred.eta_s >= 0) snprintf(etaTxt, sizeof(etaTxt), "%.0fs", g_pred.eta_s);
    else strcpy(etaTxt, "--");
    Serial.printf("[%lu] seq=%lu dist=%s mm nivel=%s cm vel=%s cm/min q=%s estado=%s%s p=%s eta=%s ok=%u bad=%u wifi=%s\n",
                  (unsigned long)now, (unsigned long)g_seq, distTxt, levelTxt, rateTxt,
                  lvl::qualityName(q), lvl::stateName(g_state), g_prealert ? "+PRE-ALERTA" : "",
                  probTxt, etaTxt, sr.frames_ok, sr.frames_bad, connected ? "ok" : "OFF");

    // 5. envio (não bloqueia além do timeout; falha não afeta os LEDs)
    sendReading(lvl::qualityName(q), g_state, hasLevel, sr.distance_mm, level_cm,
                hasRate, rate, sr.frames_ok, sr.frames_bad, g_pred, g_prealert);
}
