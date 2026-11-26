// Testes da previsão dentro do ESP32 (firmware/lib/Predictor), sem Arduino.
// Compara o C++ com o Python (ml/features.py + modelo) usando os casos
// gerados por ml/export_c.py em tests/predictor_vectors.h.
//
// g++ -std=c++17 -Ifirmware/lib/Predictor -Ifirmware/test/test_predictor tests/test_predictor.cpp -o test_predictor
#include <cmath>
#include <cstdio>
#include "Predictor.h"
#include "predictor_vectors.h"

static int g_fail = 0, g_total = 0;
#define CHECK(cond, msg) do { ++g_total; if (!(cond)) { ++g_fail; std::printf("FALHOU: %s\n", msg); } } while (0)

static bool near(float a, float b, float tol) { return std::fabs(a - b) <= tol * (1.0f + std::fabs(b)); }

static pred::History fromCase(const VecCase& c) {
    pred::History h;
    for (int i = 0; i < c.n; ++i) h.push(c.s[i].t, c.s[i].valid, c.s[i].level);
    return h;
}

int main() {
    // 1. Paridade Python x C++ em todos os casos gerados
    int feat_ok = 0, prob_ok = 0;
    for (int k = 0; k < VEC_N; ++k) {
        const VecCase& c = VEC_CASES[k];
        pred::History h = fromCase(c);
        float f[pred::N_FEATURES];
        bool has = pred::buildFeatures(h, c.t_now, VEC_ALERT_CM, VEC_WINDOW_S, f);
        bool same = (has == c.has_features);
        if (has && same) {
            for (int i = 0; i < pred::N_FEATURES; ++i) same = same && near(f[i], c.features[i], 2e-3f);
            if (same) ++feat_ok;
            if (near(pred::probability(f), c.prob, 2e-3f) || std::fabs(pred::probability(f) - c.prob) < 1e-4f) ++prob_ok;
            else std::printf("  caso %d: prob C++=%.6f Python=%.6f\n", k, pred::probability(f), c.prob);
        } else if (same) { ++feat_ok; ++prob_ok; }
        if (!same) std::printf("  caso %d: features diferentes do Python\n", k);
    }
    CHECK(feat_ok == VEC_N, "features iguais as do Python em todos os casos");
    CHECK(prob_ok == VEC_N, "probabilidade igual a do Python em todos os casos");

    // 2. Falha na leitura atual => sem previsão (nunca nível zero)
    {
        pred::History h;
        h.push(0, true, 3.0f); h.push(5, true, 3.2f); h.push(10, false, 0.0f);
        pred::Result r = pred::predict(h, 10, 12.0f);
        CHECK(!r.available && !r.prealert, "falha atual nao gera previsao nem pre-alerta");
    }
    // 3. Já no alerta => sem previsão (a regra de limiar já avisa)
    {
        pred::History h;
        h.push(0, true, 11.0f); h.push(5, true, 12.5f);
        CHECK(!pred::predict(h, 5, 12.0f).available, "nivel ja no alerta nao gera previsao");
    }
    // 4. Subida rápida perto do alerta => probabilidade maior que nível parado longe
    {
        pred::History rapido, parado;
        for (int i = 0; i < 7; ++i) {
            rapido.push(5.0f * i, true, 6.0f + 0.8f * i);   // ~9,6 cm/min até 10,8 cm
            parado.push(5.0f * i, true, 3.0f);
        }
        pred::Result a = pred::predict(rapido, 30, 12.0f), b = pred::predict(parado, 30, 12.0f);
        CHECK(a.available && b.available, "ambos com previsao");
        CHECK(a.probability > b.probability, "subida rapida tem probabilidade maior");
        CHECK(a.prealert && !b.prealert, "pre-alerta so na subida rapida");
        CHECK(a.eta_s > 0 && a.eta_s < 30, "tempo estimado ate o alerta < 30 s na subida rapida");
        CHECK(b.eta_s < 0, "nivel parado: sem estimativa de tempo");
    }
    // 5. Leituras fora da janela de 30 s não entram
    {
        pred::History h;
        h.push(0, true, 1.0f);                       // fora da janela (t_now - 30)
        for (int i = 1; i <= 6; ++i) h.push(5.0f * i + 1, true, 5.0f);
        float f[pred::N_FEATURES];
        CHECK(pred::buildFeatures(h, 31, 12.0f, 30.0f, f), "features montadas");
        CHECK(f[7] == 6.0f && std::fabs(f[5]) < 1e-6f, "leitura antiga fora da janela foi ignorada");
    }
    // 6. Histórico circular: mais de 32 leituras não quebra e usa as recentes
    {
        pred::History h;
        for (int i = 0; i < 100; ++i) h.push(5.0f * i, true, 2.0f);
        CHECK(h.size() == pred::History::CAP, "historico limitado a CAP");
        CHECK(std::fabs(h.at(h.size() - 1).t_s - 495.0f) < 1e-3f, "ultima leitura e a mais recente");
    }

    std::printf("%d/%d verificacoes OK (%d casos Python x C++)\n", g_total - g_fail, g_total, VEC_N);
    return g_fail ? 1 : 0;
}
