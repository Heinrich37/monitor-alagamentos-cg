// HcSr04Logic.h - Conversão do pulso de eco do HC-SR04 em distância e
// resumo de várias medidas (mediana + verificação de dispersão).
// Sem dependência do Arduino (testável no PC).
//
// Funcionamento do HC-SR04 (ver docs/01_verificacao_tecnica.md):
//   - pulso de ≥ 10 µs no TRIG dispara 8 ciclos de ultrassom a 40 kHz;
//   - o pino ECHO fica em nível ALTO pelo tempo de ida e volta do som;
//   - distância = tempo × velocidade do som / 2.
// O ECHO sai em 5 V quando o módulo é alimentado em 5 V: use divisor de
// tensão antes do GPIO do ESP32.
#pragma once
#include <stdint.h>
#include "LevelLogic.h"

namespace hcsr04 {

// Velocidade do som no ar (m/s) aproximada pela temperatura (°C).
inline float soundSpeedMs(float temp_c) {
    return 331.3f + 0.606f * temp_c;
}

// Converte a duração do eco (µs) em milímetros. 0 µs = sem eco -> 0 mm.
inline uint16_t echoUsToMm(uint32_t echo_us, float temp_c) {
    if (echo_us == 0) return 0;
    // velocidade em mm/µs = m/s / 1000; divide por 2 (ida e volta)
    float mm = static_cast<float>(echo_us) * soundSpeedMs(temp_c) / 1000.0f / 2.0f;
    if (mm > 65535.0f) mm = 65535.0f;
    return static_cast<uint16_t>(mm + 0.5f);
}

// Tempo máximo de espera do eco (µs) para uma distância máxima (mm),
// com folga de 20 %. Evita esperar o 1 s padrão do pulseIn.
inline uint32_t echoTimeoutUs(uint16_t max_mm, float temp_c) {
    float us = 2.0f * static_cast<float>(max_mm) * 1000.0f / soundSpeedMs(temp_c);
    return static_cast<uint32_t>(us * 1.2f);
}

struct Summary {
    lvl::Quality quality = lvl::Quality::Timeout;
    uint16_t distance_mm = 0;   // mediana das medidas válidas
    uint8_t valid = 0;          // medidas com eco
    uint8_t missing = 0;        // medidas sem eco (timeout)
    uint16_t spread_mm = 0;     // máx - mín das medidas válidas
};

// Resume 'n' medidas (0 = sem eco). Regras:
//   - menos de 'min_valid' ecos      -> Timeout  (falha, sem nível)
//   - dispersão > 'max_spread_mm'    -> Unstable (falha, sem nível)
//   - caso contrário                 -> Ok com a MEDIANA
// A verificação de faixa (zona cega, fundo) é feita depois, em lvl::checkRange.
inline Summary summarize(const uint16_t* mm, uint8_t n, uint8_t min_valid, uint16_t max_spread_mm) {
    Summary s;
    uint16_t v[16];
    if (n > 16) n = 16;
    for (uint8_t i = 0; i < n; ++i) {
        if (mm[i] == 0) { s.missing++; continue; }
        v[s.valid++] = mm[i];
    }
    if (s.valid == 0 || s.valid < min_valid) { s.quality = lvl::Quality::Timeout; return s; }
    // ordenação por inserção (n pequeno)
    for (uint8_t i = 1; i < s.valid; ++i) {
        uint16_t x = v[i]; int8_t j = static_cast<int8_t>(i) - 1;
        while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; --j; }
        v[j + 1] = x;
    }
    s.spread_mm = v[s.valid - 1] - v[0];
    s.distance_mm = (s.valid % 2) ? v[s.valid / 2]
                                  : static_cast<uint16_t>((v[s.valid / 2 - 1] + v[s.valid / 2] + 1) / 2);
    s.quality = (s.spread_mm > max_spread_mm) ? lvl::Quality::Unstable : lvl::Quality::Ok;
    return s;
}

} // namespace hcsr04
