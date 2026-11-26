// Predictor.h - Previsão experimental de alerta DENTRO do ESP32.
//
// O que faz: guarda as últimas leituras, monta as MESMAS 9 features de
// ml/features.py e aplica a regressão logística exportada por
// ml/export_c.py (PredictorModel.h). O resultado é a probabilidade de o
// nível atingir o ALERTA dentro do horizonte (30 s na bancada).
//
// Também calcula uma estimativa de tempo até o alerta pela TENDÊNCIA
// (margem / velocidade). Essa estimativa é uma conta simples, NÃO é IA.
//
// Regras de segurança:
//  - leitura atual com falha => sem previsão (nunca "nível zero");
//  - nível já no alerta => sem previsão (a regra de limiar já avisa).
//
// Sem dependência do Arduino: testado no PC por tests/test_predictor.cpp.
#pragma once
#include <math.h>
#include <stdint.h>
#include "PredictorModel.h"

namespace pred {

static const int N_FEATURES = PRED_N_FEATURES;

struct Sample {
    float t_s;        // tempo da leitura (s); no ESP32, millis()/1000
    bool valid;       // leitura com qualidade "ok"
    float level_cm;   // só vale quando valid = true
};

// Histórico circular das últimas leituras (válidas e com falha).
class History {
public:
    static const int CAP = 32;
    void clear() { n_ = 0; head_ = 0; }
    void push(float t_s, bool valid, float level_cm) {
        buf_[head_] = {t_s, valid, valid ? level_cm : 0.0f};
        head_ = (head_ + 1) % CAP;
        if (n_ < CAP) ++n_;
    }
    int size() const { return n_; }
    // i = 0 é a mais antiga; i = size()-1 é a mais recente
    const Sample& at(int i) const { return buf_[(head_ - n_ + i + CAP * 2) % CAP]; }
private:
    Sample buf_[CAP] = {};
    int n_ = 0;
    int head_ = 0;
};

// Inclinação por mínimos quadrados (unidades/s); 0 se < 2 pontos.
inline float slope(const float* ts, const float* ys, int n) {
    if (n < 2) return 0.0f;
    double mt = 0, my = 0;
    for (int i = 0; i < n; ++i) { mt += ts[i]; my += ys[i]; }
    mt /= n; my /= n;
    double num = 0, den = 0;
    for (int i = 0; i < n; ++i) { num += (ts[i] - mt) * (ys[i] - my); den += (ts[i] - mt) * (ts[i] - mt); }
    return den > 0 ? static_cast<float>(num / den) : 0.0f;
}

// Mesmo cálculo de ml/features.py::build_features. Retorna false quando não
// há leitura válida ATUAL (falha) ou não há leituras na janela.
inline bool buildFeatures(const History& h, float t_now, float alert_cm, float window_s,
                          float out[N_FEATURES]) {
    float ts[History::CAP], ys[History::CAP];
    int n_past = 0, n_valid = 0;
    const Sample* current = nullptr;
    for (int i = 0; i < h.size(); ++i) {
        const Sample& s = h.at(i);
        if (s.t_s > t_now || s.t_s <= t_now - window_s) continue;
        ++n_past;
        current = &s;
        if (s.valid) { ts[n_valid] = s.t_s - t_now; ys[n_valid] = s.level_cm; ++n_valid; }
    }
    if (n_past == 0 || current == nullptr || !current->valid) return false;

    const float level = ys[n_valid - 1];
    float rate_last = 0.0f;
    float gap = window_s;
    if (n_valid >= 2) {
        const float dt = ts[n_valid - 1] - ts[n_valid - 2];
        gap = dt;
        if (dt > 0) rate_last = (ys[n_valid - 1] - ys[n_valid - 2]) * 60.0f / dt;
    }
    const float rate_window = slope(ts, ys, n_valid) * 60.0f;
    float delta10 = 0.0f;
    for (int i = 0; i < n_valid; ++i) {
        if (ts[i] >= -10.0f) { delta10 = level - ys[i]; break; }
    }
    out[0] = level;
    out[1] = alert_cm - level;
    out[2] = rate_last;
    out[3] = rate_window;
    out[4] = delta10;
    out[5] = level - ys[0];
    out[6] = static_cast<float>(n_valid) / static_cast<float>(n_past);
    out[7] = static_cast<float>(n_valid);
    out[8] = gap;
    return true;
}

// Probabilidade (0 a 1) da regressão logística exportada.
inline float probability(const float f[N_FEATURES]) {
    double z = MODEL_INTERCEPT;
    for (int i = 0; i < N_FEATURES; ++i) {
        const float s = MODEL_SCALE[i] != 0.0f ? MODEL_SCALE[i] : 1.0f;
        z += MODEL_COEF[i] * (f[i] - MODEL_MEAN[i]) / s;
    }
    return static_cast<float>(1.0 / (1.0 + exp(-z)));
}

// Tempo estimado até o alerta pela tendência da janela (NÃO é IA).
// -1 = não está subindo de forma perceptível (sem estimativa).
inline float etaSeconds(const float f[N_FEATURES], float min_rate_cm_min = 0.1f) {
    const float margin = f[1];
    const float rate = f[3];
    if (margin <= 0.0f) return 0.0f;
    if (rate < min_rate_cm_min) return -1.0f;
    return margin / rate * 60.0f;
}

struct Result {
    bool available = false;   // houve previsão nesta leitura
    float probability = 0.0f;
    bool prealert = false;    // probabilidade >= limiar do modelo
    float eta_s = -1.0f;      // estimativa pela tendência (-1 = sem estimativa)
};

// Previsão completa para a leitura mais recente do histórico.
inline Result predict(const History& h, float t_now, float alert_cm) {
    Result r;
    float f[N_FEATURES];
    if (!buildFeatures(h, t_now, alert_cm, MODEL_WINDOW_S, f)) return r;   // falha: sem previsão
    if (f[0] >= alert_cm) return r;                                         // já em alerta
    r.available = true;
    r.probability = probability(f);
    r.prealert = r.probability >= MODEL_THRESHOLD;
    r.eta_s = etaSeconds(f);
    return r;
}

} // namespace pred
