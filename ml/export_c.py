"""Exporta o modelo treinado (StandardScaler + LogisticRegression) para C++,
para que o próprio ESP32 faça a previsão, sem notebook e sem internet.

Gera:
  firmware/lib/Predictor/PredictorModel.h   parâmetros do modelo (médias,
                                            escalas, coeficientes, limiar)
  firmware/test/test_predictor/predictor_vectors.h  casos de teste: o C++ do ESP32
                                            precisa dar as MESMAS features e a
                                            MESMA probabilidade que o Python

Só funciona com o modelo "logreg" (train.py --model logreg, o padrão): uma
regressão logística vira uma conta curta (soma ponderada + função logística)
que cabe com folga no ESP32. RandomForest não é exportado.

Uso (na raiz do projeto, venv ativado):
    python ml/export_c.py
Depois grave o firmware de novo (VS Code -> PlatformIO -> Upload).
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ml.features import FEATURE_NAMES, build_features  # noqa: E402

MODEL_H = ROOT / "firmware" / "lib" / "Predictor" / "PredictorModel.h"
VECTORS_H = ROOT / "firmware" / "test" / "test_predictor" / "predictor_vectors.h"


def _f(v: float, digits: int = 9) -> str:
    """Literal float de C++ sempre com ponto decimal (ex.: 30.0f, 1e-05f)."""
    txt = f"{float(v):.{digits}g}"
    if not any(c in txt for c in ".eEn"):
        txt += ".0"
    return txt + "f"


def _arr(values) -> str:
    return "{" + ", ".join(_f(v) for v in values) + "}"


def extract(bundle) -> dict:
    model = bundle["model"]
    steps = dict(getattr(model, "named_steps", {}))
    if "scaler" not in steps or "clf" not in steps or not hasattr(steps["clf"], "coef_"):
        raise SystemExit("export_c: só o modelo logreg (StandardScaler + LogisticRegression) pode ir "
                         "para o ESP32. Treine com: python ml/train.py --model logreg")
    if list(bundle["feature_names"]) != FEATURE_NAMES:
        raise SystemExit("export_c: as features do modelo não batem com ml/features.py")
    sc, clf = steps["scaler"], steps["clf"]
    return {"mean": sc.mean_, "scale": sc.scale_, "coef": clf.coef_[0],
            "intercept": float(clf.intercept_[0]), "threshold": float(bundle.get("threshold", 0.5)),
            "info": bundle.get("info", {})}


def write_model_header(p: dict, window_s: float, path: Path = MODEL_H) -> None:
    info = p["info"]
    desc = f"{info.get('name', 'logreg')} | {info.get('data_kind', '?')} | treinado {info.get('trained_at', '?')}"
    desc = desc.replace('"', "'")
    lines = [
        "// ARQUIVO GERADO por ml/export_c.py - não edite à mão.",
        f"// Gerado em {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "// Modelo: regressão logística sobre as features de ml/features.py:",
        *[f"//   [{i}] {n}" for i, n in enumerate(FEATURE_NAMES)],
        "#pragma once",
        "",
        "#define PRED_MODEL_AVAILABLE 1",
        f"#define PRED_N_FEATURES {len(FEATURE_NAMES)}",
        "",
        "namespace pred {",
        f"static const char* const MODEL_INFO = \"{desc}\";",
        f"static const float MODEL_MEAN[PRED_N_FEATURES] = {_arr(p['mean'])};",
        f"static const float MODEL_SCALE[PRED_N_FEATURES] = {_arr(p['scale'])};",
        f"static const float MODEL_COEF[PRED_N_FEATURES] = {_arr(p['coef'])};",
        f"static const float MODEL_INTERCEPT = {_f(p['intercept'])};",
        f"static const float MODEL_THRESHOLD = {_f(p['threshold'])};",
        f"static const float MODEL_HORIZON_S = {_f(info.get('horizon_s', 30.0))};",
        f"static const float MODEL_WINDOW_S = {_f(window_s)};",
        "} // namespace pred",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def _cases_from_csv(csv_path: Path, alert_cm: float, window_s: float, max_cases: int) -> list[dict]:
    """Pega janelas reais do CSV de demonstração para comparar Python x C++."""
    by_trial: dict[str, list[dict]] = {}
    with csv_path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_trial.setdefault(r["trial_id"], []).append({
                "received_epoch": float(r["received_epoch"]), "quality": r["quality"],
                "level_cm": float(r["level_cm"]) if r["level_cm"] not in ("", None) else None})
    cases = []
    for tid in sorted(by_trial):
        rows = sorted(by_trial[tid], key=lambda r: r["received_epoch"])
        for i in range(3, len(rows), 7):
            t_now = rows[i]["received_epoch"]
            win = [r for r in rows[: i + 1] if r["received_epoch"] > t_now - window_s]
            cases.append({"rows": win, "t_now": t_now})
            if len(cases) >= max_cases:
                return cases
    return cases


def write_vectors(p: dict, window_s: float, alert_cm: float, csv_path: Path, path: Path = VECTORS_H,
                  max_cases: int = 24) -> int:
    import math
    cases = _cases_from_csv(csv_path, alert_cm, window_s, max_cases) if csv_path.exists() else []
    # casos sintéticos que cobrem falha atual e leitura ruim no meio
    base = 1000.0
    cases.append({"t_now": base + 25, "rows": [
        {"received_epoch": base + 5 * i, "quality": "ok", "level_cm": 3.0 + i} for i in range(6)]})
    cases.append({"t_now": base + 15, "rows": [
        {"received_epoch": base, "quality": "ok", "level_cm": 3.0},
        {"received_epoch": base + 5, "quality": "bad_checksum", "level_cm": None},
        {"received_epoch": base + 10, "quality": "ok", "level_cm": 5.0},
        {"received_epoch": base + 15, "quality": "ok", "level_cm": 6.0}]})
    cases.append({"t_now": base + 10, "rows": [
        {"received_epoch": base, "quality": "ok", "level_cm": 3.0},
        {"received_epoch": base + 5, "quality": "ok", "level_cm": 3.2},
        {"received_epoch": base + 10, "quality": "timeout", "level_cm": None}]})

    out = ["// ARQUIVO GERADO por ml/export_c.py - casos de teste Python x C++.", "#pragma once", "",
           "struct VecSample { float t; bool valid; float level; };",
           "struct VecCase { int n; VecSample s[16]; float t_now; bool has_features; "
           "float features[9]; float prob; };", "",
           f"static const float VEC_ALERT_CM = {_f(alert_cm)};",
           f"static const float VEC_WINDOW_S = {_f(window_s)};", "static const VecCase VEC_CASES[] = {"]
    n = 0
    for c in cases:
        rows = c["rows"][-16:]
        t0 = rows[0]["received_epoch"]          # tempos relativos: cabe em float sem perder precisão
        feats = build_features(rows, c["t_now"], alert_cm, window_s)
        prob = 0.0
        if feats is not None:
            z = p["intercept"] + sum(cf * (x - m) / s for cf, x, m, s in
                                     zip(p["coef"], feats, p["mean"], p["scale"]))
            prob = 1.0 / (1.0 + math.exp(-z))
        samples = ", ".join(
            f"{{{_f(r['received_epoch'] - t0, 7)}, {'true' if r['quality'] == 'ok' else 'false'}, "
            f"{_f(r['level_cm'] if r['level_cm'] is not None else 0.0, 7)}}}" for r in rows)
        fe = _arr(feats if feats is not None else [0.0] * len(FEATURE_NAMES))
        out.append(f"  {{{len(rows)}, {{{samples}}}, {_f(c['t_now'] - t0, 7)}, "
                   f"{'true' if feats is not None else 'false'}, {fe}, {_f(prob, 7)}}},")
        n += 1
    out += ["};", f"static const int VEC_N = {n};", ""]
    path.write_text("\n".join(out), encoding="utf-8")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "ml" / "models" / "model.joblib"))
    ap.add_argument("--window", type=float, default=30.0)
    ap.add_argument("--alert", type=float, default=12.0)
    ap.add_argument("--csv", default=str(ROOT / "data" / "demo_simulated_readings.csv"))
    a = ap.parse_args(argv)
    bundle = joblib.load(a.model)
    p = extract(bundle)
    write_model_header(p, a.window)
    n = write_vectors(p, a.window, a.alert, Path(a.csv))
    print(f"[export_c] modelo -> {MODEL_H}")
    print(f"[export_c] {n} casos de teste -> {VECTORS_H}")
    print(f"[export_c] {p['info'].get('name')} · {p['info'].get('data_kind')}")
    if not p["info"].get("evaluation_valid", False):
        print("[export_c] AVISO: avaliação ainda não é válida (ver ml/reports/metrics.md). "
              "O ESP32 vai rodar um modelo de DEMONSTRAÇÃO.")
    print("[export_c] grave o firmware de novo para o ESP32 usar este modelo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
