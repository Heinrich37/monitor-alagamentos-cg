// LevelLogic.h - Conversão distância -> nível, qualidade da leitura,
// classificação por limiares e velocidade de subida.
// Sem dependência do Arduino (testável no PC).
#pragma once
#include <stdint.h>

namespace lvl {

enum class Quality : uint8_t {
    Ok = 0,          // leitura válida
    NoFrame,         // nenhum quadro recebido no período
    BadChecksum,     // só chegaram quadros com checksum inválido
    OutOfRange,      // distância fora da faixa útil / abaixo do fundo
    Timeout,         // HC-SR04: eco não retornou (sem medida)
    Unstable         // HC-SR04: medidas repetidas muito diferentes entre si
};

enum class State : uint8_t {
    Normal = 0,
    Attention,
    Alert,
    Fault            // falha de sensor: NÃO é "nível zero"
};

inline const char* qualityName(Quality q) {
    switch (q) {
        case Quality::Ok: return "ok";
        case Quality::NoFrame: return "no_frame";
        case Quality::BadChecksum: return "bad_checksum";
        case Quality::OutOfRange: return "out_of_range";
        case Quality::Timeout: return "timeout";
        case Quality::Unstable: return "unstable";
    }
    return "unknown";
}

inline const char* stateName(State s) {
    switch (s) {
        case State::Normal: return "NORMAL";
        case State::Attention: return "ATTENTION";
        case State::Alert: return "ALERT";
        case State::Fault: return "FAULT";
    }
    return "UNKNOWN";
}

struct Config {
    uint16_t ref_distance_mm;        // sensor -> fundo (recipiente vazio)
    uint16_t sensor_min_mm;          // zona cega
    uint16_t sensor_max_mm;          // alcance máximo
    uint16_t below_floor_tol_mm;     // tolerância além do fundo
    float attention_cm;
    float alert_cm;
};

// Verifica se a distância medida é fisicamente plausível.
inline Quality checkRange(uint16_t distance_mm, const Config& c) {
    if (distance_mm < c.sensor_min_mm) return Quality::OutOfRange;
    if (distance_mm > c.sensor_max_mm) return Quality::OutOfRange;
    if (distance_mm > c.ref_distance_mm + c.below_floor_tol_mm) return Quality::OutOfRange;
    return Quality::Ok;
}

// nível (cm) = (referência - distância) / 10. Pode ser levemente negativo
// (dentro da tolerância) por ruído com o recipiente vazio.
inline float levelCm(uint16_t distance_mm, const Config& c) {
    return (static_cast<float>(c.ref_distance_mm) - static_cast<float>(distance_mm)) / 10.0f;
}

inline State classify(float level_cm, const Config& c) {
    if (level_cm >= c.alert_cm) return State::Alert;
    if (level_cm >= c.attention_cm) return State::Attention;
    return State::Normal;
}

// Velocidade de subida em cm/min usando o tempo REAL entre duas leituras
// válidas (dt_ms vindo de millis()). Retorna 0 se dt inválido.
inline float riseRateCmPerMin(float prev_level_cm, float cur_level_cm, uint32_t dt_ms) {
    if (dt_ms == 0) return 0.0f;
    return (cur_level_cm - prev_level_cm) * 60000.0f / static_cast<float>(dt_ms);
}

} // namespace lvl
