// Teste nativo (PC) da lógica do HC-SR04: conversão eco -> mm e resumo
// por mediana com detecção de ausência de eco e de dispersão.
// Compilar e executar:
//   g++ -std=c++17 -Ifirmware/lib/LevelLogic -Ifirmware/lib/HcSr04Logic tests/test_hcsr04_logic.cpp -o test_hcsr04 && ./test_hcsr04
#include <cstdio>
#include <cstdint>
#include <string_view>
#include "HcSr04Logic.h"

static int fails = 0, passes = 0;
#define CHECK(cond, msg) do { if (cond) { ++passes; } else { ++fails; printf("FALHOU: %s (linha %d)\n", msg, __LINE__); } } while (0)

int main() {
    // velocidade do som a 20 °C ~ 343,4 m/s
    float v = hcsr04::soundSpeedMs(20.0f);
    CHECK(v > 343.0f && v < 343.8f, "velocidade do som a 20 C");

    // 1749 us a 20 °C ~ 300 mm (ida e volta)
    uint16_t d = hcsr04::echoUsToMm(1749, 20.0f);
    CHECK(d >= 299 && d <= 301, "1749 us -> ~300 mm");
    CHECK(hcsr04::echoUsToMm(0, 25.0f) == 0, "sem eco -> 0 (marcador de ausencia)");

    // timeout cobre a distância máxima com folga
    uint32_t to = hcsr04::echoTimeoutUs(4000, 25.0f);
    CHECK(hcsr04::echoUsToMm(to, 25.0f) > 4000, "timeout cobre o alcance maximo");
    CHECK(to < 40000, "timeout bem menor que o padrao de 1 s");

    // mediana com 5 medidas boas
    uint16_t a[5] = {205, 200, 203, 201, 202};
    auto s = hcsr04::summarize(a, 5, 3, 30);
    CHECK(s.quality == lvl::Quality::Ok, "5 medidas proximas -> ok");
    CHECK(s.distance_mm == 202, "mediana = 202");
    CHECK(s.valid == 5 && s.missing == 0, "contagem de ecos");

    // um eco faltando ainda é ok; mediana dos 4 restantes
    uint16_t b[5] = {200, 0, 204, 202, 206};
    s = hcsr04::summarize(b, 5, 3, 30);
    CHECK(s.quality == lvl::Quality::Ok && s.missing == 1, "1 eco ausente tolerado");
    CHECK(s.distance_mm == 203, "mediana par arredondada");

    // poucos ecos -> timeout (falha, nunca nível zero)
    uint16_t c[5] = {0, 0, 0, 210, 0};
    s = hcsr04::summarize(c, 5, 3, 30);
    CHECK(s.quality == lvl::Quality::Timeout, "poucos ecos -> timeout");
    uint16_t z[5] = {0, 0, 0, 0, 0};
    s = hcsr04::summarize(z, 5, 3, 30);
    CHECK(s.quality == lvl::Quality::Timeout && s.valid == 0, "sensor desconectado -> timeout");

    // medidas dispersas -> unstable
    uint16_t e[5] = {200, 201, 320, 199, 202};
    s = hcsr04::summarize(e, 5, 3, 30);
    CHECK(s.quality == lvl::Quality::Unstable, "dispersao grande -> unstable");
    CHECK(s.spread_mm == 121, "dispersao calculada");

    CHECK(lvl::Quality::Timeout != lvl::Quality::Ok, "timeout nao e ok");
    CHECK(std::string_view(lvl::qualityName(lvl::Quality::Timeout)) == "timeout", "nome timeout");
    CHECK(std::string_view(lvl::qualityName(lvl::Quality::Unstable)) == "unstable", "nome unstable");

    printf("%d testes passaram, %d falharam\n", passes, fails);
    return fails == 0 ? 0 : 1;
}
