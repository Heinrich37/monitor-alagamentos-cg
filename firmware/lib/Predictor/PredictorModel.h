// ARQUIVO GERADO por ml/export_c.py - não edite à mão.
// Gerado em 2026-11-25T13:44:54+00:00
// Modelo: regressão logística sobre as features de ml/features.py:
//   [0] level_cm
//   [1] margin_to_alert_cm
//   [2] rate_last_cm_min
//   [3] rate_window_cm_min
//   [4] delta_10s_cm
//   [5] delta_window_cm
//   [6] valid_fraction
//   [7] n_valid
//   [8] gap_s
#pragma once

#define PRED_MODEL_AVAILABLE 1
#define PRED_N_FEATURES 9

namespace pred {
static const char* const MODEL_INFO = "logreg (alerta em 30 s) | demonstração com dados simulados | treinado 2026-11-15T20:17:25+00:00";
static const float MODEL_MEAN[PRED_N_FEATURES] = {5.94206897f, 6.05793103f, 0.81192796f, 0.731662456f, 0.0912643678f, 0.250114943f, 0.9727422f, 5.68275862f, 6.20665517f};
static const float MODEL_SCALE[PRED_N_FEATURES] = {2.65030909f, 2.65030909f, 3.38103557f, 2.73037289f, 0.391715369f, 1.12281204f, 0.1055197f, 1.63033082f, 5.12790785f};
static const float MODEL_COEF[PRED_N_FEATURES] = {1.93772206f, -1.93772206f, 0.954916467f, 0.873440882f, -0.187920034f, 1.25305256f, 0.0444283167f, 0.268029243f, -0.00954558211f};
static const float MODEL_INTERCEPT = -9.16771607f;
static const float MODEL_THRESHOLD = 0.5f;
static const float MODEL_HORIZON_S = 30.0f;
static const float MODEL_WINDOW_S = 30.0f;
} // namespace pred
