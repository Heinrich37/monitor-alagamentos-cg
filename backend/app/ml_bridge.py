"""Ponte opcional com o modelo de ML experimental.

Se ml/models/model.joblib não existir (ou joblib/scikit-learn não estiverem
instalados), o backend continua funcionando normalmente e o painel mostra
"modelo indisponível". Nunca lança exceção para o chamador.

Além da probabilidade, devolve o que o painel de explicação precisa:
  * features (valores em português) usadas na previsão;
  * contribuição de cada feature (regressão logística: coef × valor
    padronizado) -> "por que a IA disse isso";
  * regra de tendência (NÃO é IA) e tempo estimado até o alerta pela
    tendência (margem / velocidade), para comparação lado a lado.
"""
from __future__ import annotations

import logging
import math
import sys
from typing import Optional

from .config import ML_MODEL_PATH, PROJECT_DIR, SETTINGS

log = logging.getLogger("nivel.ml")

# permite "from ml.features import ..." a partir da raiz do projeto
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

try:
    from ml.features import FEATURE_NAMES, build_features, simple_rule_predict  # noqa: E402
except Exception as exc:  # pragma: no cover
    build_features = None
    FEATURE_NAMES = []
    simple_rule_predict = None
    log.warning("ml.features indisponível: %s", exc)

FEATURE_LABELS_PT = {
    "level_cm": "nível atual (cm)",
    "margin_to_alert_cm": "quanto falta para o alerta (cm)",
    "rate_last_cm_min": "velocidade na última leitura (cm/min)",
    "rate_window_cm_min": "velocidade média em 30 s (cm/min)",
    "delta_10s_cm": "quanto subiu em 10 s (cm)",
    "delta_window_cm": "quanto subiu em 30 s (cm)",
    "valid_fraction": "fração de leituras boas",
    "n_valid": "nº de leituras boas na janela",
    "gap_s": "tempo desde a leitura anterior (s)",
}

_model_bundle = None
_model_mtime: Optional[float] = None


def _load():
    global _model_bundle, _model_mtime
    try:
        if not ML_MODEL_PATH.exists():
            _model_bundle = None
            return None
        mtime = ML_MODEL_PATH.stat().st_mtime
        if _model_bundle is not None and mtime == _model_mtime:
            return _model_bundle
        import joblib  # import tardio: dependência opcional
        _model_bundle = joblib.load(ML_MODEL_PATH)
        _model_mtime = mtime
        log.info("modelo ML carregado: %s", _model_bundle.get("info", {}))
        return _model_bundle
    except Exception as exc:
        log.warning("não foi possível carregar o modelo ML: %s", exc)
        _model_bundle = None
        return None


def model_info() -> dict:
    """Informações do modelo para o painel (sem os dados de treino)."""
    b = _load()
    if b is None:
        return {"available": False}
    out = {"available": True, "info": b.get("info"), "threshold": b.get("threshold", 0.5),
           "feature_names": list(b.get("feature_names", [])),
           "feature_labels": [FEATURE_LABELS_PT.get(n, n) for n in b.get("feature_names", [])]}
    steps = dict(getattr(b["model"], "named_steps", {}))
    clf, sc = steps.get("clf"), steps.get("scaler")
    if clf is not None and hasattr(clf, "coef_"):
        out["coefficients"] = [round(float(c), 6) for c in clf.coef_[0]]
        out["intercept"] = round(float(clf.intercept_[0]), 6)
    if sc is not None and hasattr(sc, "mean_"):
        # usados pelo "Experimente a IA" do painel: o mesmo cálculo, feito no navegador
        out["mean"] = [round(float(m), 6) for m in sc.mean_]
        out["scale"] = [round(float(s), 6) for s in sc.scale_]
    return out


def eta_by_trend(features, min_rate_cm_min: float = 0.1) -> Optional[float]:
    """Tempo (s) até o alerta extrapolando a velocidade média (NÃO é IA).
    None = não está subindo de forma perceptível. Igual ao firmware."""
    margin, rate = features[1], features[3]
    if margin <= 0:
        return 0.0
    if rate < min_rate_cm_min:
        return None
    return round(margin / rate * 60.0, 1)


def _contributions(bundle, feats) -> Optional[list[dict]]:
    steps = dict(getattr(bundle["model"], "named_steps", {}))
    sc, clf = steps.get("scaler"), steps.get("clf")
    if sc is None or clf is None or not hasattr(clf, "coef_"):
        return None
    out = []
    for name, x, m, s, c in zip(bundle["feature_names"], feats, sc.mean_, sc.scale_, clf.coef_[0]):
        z = (x - m) / s if s else 0.0
        out.append({"name": name, "label": FEATURE_LABELS_PT.get(name, name),
                    "value": round(float(x), 3), "contribution": round(float(c * z), 3)})
    return out


def predict(window: list[dict], t_now: float, alert_cm: float) -> dict:
    """Retorna dict com available/probability/label/info (+ explicação). Nunca lança."""
    out = {"available": False, "probability": None, "label": None, "info": None,
           "horizon_s": SETTINGS["ml_horizon_s"], "threshold": None, "prealert": False,
           "rule": None, "eta_s": None, "features": None, "contributions": None}
    if build_features is None:
        return out
    try:
        feats = build_features(window, t_now, alert_cm, SETTINGS["ml_window_s"])
    except Exception as exc:  # pragma: no cover
        log.warning("falha ao montar features: %s", exc)
        return out
    if feats is not None:
        out["features"] = {n: round(float(v), 3) for n, v in zip(FEATURE_NAMES, feats)}
        if feats[0] < alert_cm:
            out["rule"] = bool(simple_rule_predict(feats, SETTINGS["ml_horizon_s"]))
            out["eta_s"] = eta_by_trend(feats)
    bundle = _load()
    if bundle is None:
        return out
    try:
        out["info"] = bundle.get("info")
        out["threshold"] = bundle.get("threshold", 0.5)
        if feats is None:
            out["available"] = True
            out["label"] = "sem_previsao_falha_ou_sem_dados"
            return out
        if feats[0] >= alert_cm:
            out["available"] = True
            out["label"] = "ja_acima_do_alerta"
            return out
        proba = float(bundle["model"].predict_proba([feats])[0][1])
        if math.isnan(proba):  # pragma: no cover
            return out
        out.update({"available": True, "probability": round(proba, 3),
                    "prealert": proba >= out["threshold"],
                    "label": "atingira_alerta" if proba >= out["threshold"] else "nao_atingira_alerta",
                    "contributions": _contributions(bundle, feats)})
    except Exception as exc:
        log.warning("falha na inferência ML: %s", exc)
    return out
