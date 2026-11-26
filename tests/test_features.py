"""Testes das features do ML: só o passado entra; falha => sem previsão."""
from ml.features import FEATURE_NAMES, build_features, simple_rule_predict


def rows(levels, start=1000.0, dt=5.0, quality=None):
    out = []
    for i, lv in enumerate(levels):
        q = "ok" if (quality is None or quality[i] == "ok") else quality[i]
        out.append({"received_epoch": start + i * dt, "level_cm": lv if q == "ok" else None, "quality": q})
    return out


def test_feature_vector_shape_and_values():
    w = rows([3, 4, 5, 6, 7, 8])           # +1 cm a cada 5 s = 12 cm/min
    f = build_features(w, 1025.0, 12.0, 30.0)
    assert f is not None and len(f) == len(FEATURE_NAMES)
    assert f[0] == 8 and f[1] == 4
    assert abs(f[2] - 12.0) < 1e-6 and abs(f[3] - 12.0) < 1e-6
    assert f[6] == 1.0 and f[7] == 6


def test_only_past_is_used():
    w = rows([3, 4, 5, 6, 7, 8, 50, 60])     # dois valores futuros absurdos
    f = build_features(w, 1025.0, 12.0, 30.0)
    assert f[0] == 8                          # não vê o futuro


def test_fault_current_gives_no_prediction():
    w = rows([3, 4, 5, None], quality=["ok", "ok", "ok", "no_frame"])
    assert build_features(w, 1015.0, 12.0, 30.0) is None


def test_missing_readings_reduce_valid_fraction():
    w = rows([3, None, 5, 6], quality=["ok", "bad_checksum", "ok", "ok"])
    f = build_features(w, 1015.0, 12.0, 30.0)
    assert f[6] == 0.75 and f[7] == 3


def test_simple_rule():
    # 12 cm/min, faltam 4 cm, horizonte 30 s -> sobe 6 cm -> cruza
    assert simple_rule_predict([8, 4, 12, 12, 1, 5, 1, 6, 5], 30) == 1
    assert simple_rule_predict([8, 4, 1, 1, 0, 0.5, 1, 6, 5], 30) == 0
