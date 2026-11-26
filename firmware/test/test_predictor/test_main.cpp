// Teste da previsão rodando NO PRÓPRIO ESP32 (PlatformIO + Unity).
// Confere se o ESP32 calcula as mesmas features e a mesma probabilidade que
// o Python (casos gerados por ml/export_c.py em predictor_vectors.h).
//
// Rodar (placa no USB):   pio test -e esp32dev
// Depois grave o firmware normal de novo (Upload), porque o teste o substitui.
#include <Arduino.h>
#include <unity.h>
#include <math.h>
#include "Predictor.h"
#include "predictor_vectors.h"

static bool near(float a, float b, float tol) { return fabsf(a - b) <= tol * (1.0f + fabsf(b)); }

static pred::History fromCase(const VecCase& c) {
    pred::History h;
    for (int i = 0; i < c.n; ++i) h.push(c.s[i].t, c.s[i].valid, c.s[i].level);
    return h;
}

void test_parity_with_python() {
    char msg[96];
    for (int k = 0; k < VEC_N; ++k) {
        const VecCase& c = VEC_CASES[k];
        pred::History h = fromCase(c);
        float f[pred::N_FEATURES];
        bool has = pred::buildFeatures(h, c.t_now, VEC_ALERT_CM, VEC_WINDOW_S, f);
        snprintf(msg, sizeof(msg), "caso %d: tem features?", k);
        TEST_ASSERT_EQUAL_MESSAGE(c.has_features, has, msg);
        if (!has) continue;
        for (int i = 0; i < pred::N_FEATURES; ++i) {
            snprintf(msg, sizeof(msg), "caso %d feature %d: C++=%.5f Python=%.5f", k, i, f[i], c.features[i]);
            TEST_ASSERT_TRUE_MESSAGE(near(f[i], c.features[i], 2e-3f), msg);
        }
        float p = pred::probability(f);
        snprintf(msg, sizeof(msg), "caso %d prob: C++=%.6f Python=%.6f", k, p, c.prob);
        TEST_ASSERT_TRUE_MESSAGE(near(p, c.prob, 2e-3f) || fabsf(p - c.prob) < 1e-4f, msg);
    }
}

void test_fault_gives_no_prediction() {
    pred::History h;
    h.push(0, true, 3.0f); h.push(5, true, 3.2f); h.push(10, false, 0.0f);
    pred::Result r = pred::predict(h, 10, 12.0f);
    TEST_ASSERT_FALSE(r.available);
    TEST_ASSERT_FALSE(r.prealert);
}

void test_already_in_alert_gives_no_prediction() {
    pred::History h;
    h.push(0, true, 11.0f); h.push(5, true, 12.5f);
    TEST_ASSERT_FALSE(pred::predict(h, 5, 12.0f).available);
}

void test_fast_rise_vs_still() {
    pred::History rapido, parado;
    for (int i = 0; i < 7; ++i) {
        rapido.push(5.0f * i, true, 6.0f + 0.8f * i);
        parado.push(5.0f * i, true, 3.0f);
    }
    pred::Result a = pred::predict(rapido, 30, 12.0f), b = pred::predict(parado, 30, 12.0f);
    TEST_ASSERT_TRUE(a.available && b.available);
    TEST_ASSERT_TRUE(a.probability > b.probability);
    TEST_ASSERT_TRUE(a.prealert);
    TEST_ASSERT_FALSE(b.prealert);
    TEST_ASSERT_TRUE(a.eta_s > 0 && a.eta_s < 30);
    TEST_ASSERT_TRUE(b.eta_s < 0);
}

void test_window_and_ring_buffer() {
    pred::History h;
    h.push(0, true, 1.0f);
    for (int i = 1; i <= 6; ++i) h.push(5.0f * i + 1, true, 5.0f);
    float f[pred::N_FEATURES];
    TEST_ASSERT_TRUE(pred::buildFeatures(h, 31, 12.0f, 30.0f, f));
    TEST_ASSERT_EQUAL_FLOAT(6.0f, f[7]);
    pred::History big;
    for (int i = 0; i < 100; ++i) big.push(5.0f * i, true, 2.0f);
    TEST_ASSERT_EQUAL(pred::History::CAP, big.size());
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 495.0f, big.at(big.size() - 1).t_s);
}

void test_prediction_time_budget() {
    pred::History h;
    for (int i = 0; i < 7; ++i) h.push(5.0f * i, true, 6.0f + 0.8f * i);
    uint32_t t0 = micros();
    for (int i = 0; i < 100; ++i) (void)pred::predict(h, 30, 12.0f);
    uint32_t us = (micros() - t0) / 100;
    char msg[64];
    snprintf(msg, sizeof(msg), "previsao levou %lu us", (unsigned long)us);
    TEST_MESSAGE(msg);
    TEST_ASSERT_TRUE_MESSAGE(us < 5000, msg);   // muito menos que o intervalo de 5 s
}

void setup() {
    delay(2000);   // tempo para o monitor serial abrir
    UNITY_BEGIN();
    RUN_TEST(test_parity_with_python);
    RUN_TEST(test_fault_gives_no_prediction);
    RUN_TEST(test_already_in_alert_gives_no_prediction);
    RUN_TEST(test_fast_rise_vs_still);
    RUN_TEST(test_window_and_ring_buffer);
    RUN_TEST(test_prediction_time_budget);
    UNITY_END();
}

void loop() {}
