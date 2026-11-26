// Teste nativo (PC) do parser do A02YYUW e da lógica de nível.
// Compilar e executar (Windows, com g++ do MinGW ou PlatformIO toolchain):
//   g++ -std=c++17 -I../firmware/lib/A02Parser -I../firmware/lib/LevelLogic tests/test_a02_parser.cpp -o test_a02 && ./test_a02
// Não depende do Arduino.
#include <cstdio>
#include <cstdint>
#include <vector>
#include "A02Parser.h"
#include "LevelLogic.h"

static int fails = 0, passes = 0;
#define CHECK(cond, msg) do { if (cond) { ++passes; } else { ++fails; printf("FALHOU: %s (linha %d)\n", msg, __LINE__); } } while (0)

static std::vector<uint8_t> frame(uint16_t mm, bool corrupt = false) {
    uint8_t h = mm >> 8, l = mm & 0xFF;
    uint8_t s = a02::checksum(h, l);
    if (corrupt) s ^= 0x01;
    return {0xFF, h, l, s};
}

int main() {
    // --- checksum conforme documentação: (0xFF + H + L) & 0xFF
    CHECK(a02::checksum(0x07, 0xA1) == ((0xFF + 0x07 + 0xA1) & 0xFF), "checksum formula");

    // --- quadro válido: 1953 mm = 0x07A1
    auto f = frame(1953);
    auto r = a02::parseFrame(f.data());
    CHECK(r.status == a02::FrameStatus::Ok, "quadro valido");
    CHECK(r.distance_mm == 1953, "distancia 1953");

    // --- checksum inválido rejeitado
    auto fb = frame(1953, true);
    CHECK(a02::parseFrame(fb.data()).status == a02::FrameStatus::BadChecksum, "checksum invalido");

    // --- cabeçalho inválido
    uint8_t bad[4] = {0x12, 0x07, 0xA1, 0xA7};
    CHECK(a02::parseFrame(bad).status == a02::FrameStatus::BadHeader, "cabecalho invalido");

    // --- parser de fluxo: lixo + quadro válido + quadro corrompido + válido
    a02::StreamParser sp;
    std::vector<uint8_t> stream = {0x00, 0x33};
    auto a = frame(250); stream.insert(stream.end(), a.begin(), a.end());
    auto b = frame(260, true); stream.insert(stream.end(), b.begin(), b.end());
    auto c = frame(270); stream.insert(stream.end(), c.begin(), c.end());
    int ok = 0, badc = 0; uint16_t last = 0;
    for (uint8_t byte : stream) {
        auto fr = sp.feed(byte);
        if (fr.status == a02::FrameStatus::Ok) { ok++; last = fr.distance_mm; }
        else if (fr.status == a02::FrameStatus::BadChecksum) badc++;
    }
    CHECK(ok == 2, "dois quadros validos no fluxo");
    CHECK(badc == 1, "um quadro com checksum invalido");
    CHECK(last == 270, "ultimo valor valido = 270");
    CHECK(sp.droppedBytes() == 2, "2 bytes de lixo descartados");

    // --- ressincronização quando o fluxo começa no meio de um quadro
    a02::StreamParser sp2;
    std::vector<uint8_t> s2 = {0xA1, 0xA7};      // cauda de um quadro anterior
    auto d = frame(300); s2.insert(s2.end(), d.begin(), d.end());
    int ok2 = 0;
    for (uint8_t byte : s2) if (sp2.feed(byte).status == a02::FrameStatus::Ok) ok2++;
    CHECK(ok2 == 1, "ressincroniza no proximo 0xFF");

    // --- valor com DATA_L = 0xFF (255 mm) não confunde o parser
    a02::StreamParser sp3;
    auto e = frame(255); auto g = frame(256);
    std::vector<uint8_t> s3; s3.insert(s3.end(), e.begin(), e.end()); s3.insert(s3.end(), g.begin(), g.end());
    int ok3 = 0;
    for (uint8_t byte : s3) if (sp3.feed(byte).status == a02::FrameStatus::Ok) ok3++;
    CHECK(ok3 == 2, "DATA_L=0xFF tratado corretamente");

    // --- lógica de nível
    lvl::Config cfg{300, 30, 4500, 20, 8.0f, 12.0f};
    CHECK(lvl::checkRange(20, cfg) == lvl::Quality::OutOfRange, "abaixo da zona cega");
    CHECK(lvl::checkRange(330, cfg) == lvl::Quality::OutOfRange, "alem do fundo + tolerancia");
    CHECK(lvl::checkRange(310, cfg) == lvl::Quality::Ok, "dentro da tolerancia do fundo");
    CHECK(lvl::checkRange(5000, cfg) == lvl::Quality::OutOfRange, "acima do alcance");
    CHECK(lvl::levelCm(300, cfg) == 0.0f, "recipiente vazio = 0 cm");
    CHECK(lvl::levelCm(200, cfg) == 10.0f, "distancia 200 -> nivel 10 cm");
    CHECK(lvl::classify(5.0f, cfg) == lvl::State::Normal, "5 cm normal");
    CHECK(lvl::classify(8.0f, cfg) == lvl::State::Attention, "8 cm atencao (>=)");
    CHECK(lvl::classify(12.0f, cfg) == lvl::State::Alert, "12 cm alerta (>=)");
    // velocidade: +2 cm em 5000 ms = 24 cm/min
    float rate = lvl::riseRateCmPerMin(10.0f, 12.0f, 5000);
    CHECK(rate > 23.99f && rate < 24.01f, "velocidade 24 cm/min");
    CHECK(lvl::riseRateCmPerMin(1, 2, 0) == 0.0f, "dt=0 nao divide por zero");

    printf("%d testes passaram, %d falharam\n", passes, fails);
    return fails == 0 ? 0 : 1;
}
