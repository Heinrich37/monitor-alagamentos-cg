"""Construção de features para a tarefa preditiva experimental.

Tarefa: dado o histórico até o instante t, estimar se o nível atingirá o
limiar de ALERTA dentro dos próximos `horizon_s` segundos (30 s na bancada).

REGRA FUNDAMENTAL: as features usam SOMENTE leituras com received_epoch <= t.
Leituras futuras são usadas apenas em `prepare_data.py` para construir o
rótulo. Este módulo é compartilhado pelo backend (inferência em tempo real)
e pelos scripts de treino, garantindo que as features sejam idênticas.

Observação: aqui só entram leituras do passado; "prever um cruzamento
futuro" é diferente de "detectar nível já acima do limite". Exemplos em que
o nível atual já está >= alerta são EXCLUÍDOS do conjunto (ver prepare_data),
porque neles não há nada a prever.
"""
from __future__ import annotations

from typing import Optional, Sequence

FEATURE_NAMES = [
    "level_cm",            # nível atual
    "margin_to_alert_cm",  # alert_cm - level_cm (quanto falta)
    "rate_last_cm_min",    # velocidade entre as 2 últimas leituras válidas
    "rate_window_cm_min",  # velocidade média na janela (regressão simples)
    "delta_10s_cm",        # variação do nível nos últimos ~10 s
    "delta_window_cm",     # variação do nível na janela toda
    "valid_fraction",      # fração de leituras válidas na janela
    "n_valid",             # nº de leituras válidas na janela
    "gap_s",               # tempo desde a leitura válida anterior
]


def _slope(ts: Sequence[float], ys: Sequence[float]) -> float:
    """Inclinação (unidades/s) por mínimos quadrados; 0 se <2 pontos."""
    n = len(ts)
    if n < 2:
        return 0.0
    mt = sum(ts) / n
    my = sum(ys) / n
    num = sum((t - mt) * (y - my) for t, y in zip(ts, ys))
    den = sum((t - mt) ** 2 for t in ts)
    return num / den if den > 0 else 0.0


def build_features(window: Sequence[dict], t_now: float, alert_cm: float,
                   window_s: float = 30.0) -> Optional[list[float]]:
    """Monta o vetor de features a partir das leituras com received_epoch <= t_now.

    `window` é uma lista de dicts (linhas da tabela readings ou equivalentes)
    ordenada por tempo. Retorna None quando não há leitura válida atual, ou
    seja, quando a situação é de FALHA: o modelo não deve opinar nesse caso.
    """
    past = [r for r in window if r["received_epoch"] <= t_now and r["received_epoch"] > t_now - window_s]
    if not past:
        return None
    current = past[-1]
    if current.get("quality") != "ok" or current.get("level_cm") is None:
        return None  # falha de leitura atual: sem previsão
    valid = [r for r in past if r.get("quality") == "ok" and r.get("level_cm") is not None]
    ts = [r["received_epoch"] - t_now for r in valid]      # tempos relativos (<=0)
    ys = [float(r["level_cm"]) for r in valid]
    level = ys[-1]

    rate_last = 0.0
    gap = window_s
    if len(valid) >= 2:
        dt = ts[-1] - ts[-2]
        gap = dt
        if dt > 0:
            rate_last = (ys[-1] - ys[-2]) * 60.0 / dt
    rate_window = _slope(ts, ys) * 60.0

    # variação nos últimos ~10 s: compara com a leitura válida mais antiga dentro de 10 s
    recent10 = [y for t, y in zip(ts, ys) if t >= -10.0]
    delta10 = level - recent10[0] if recent10 else 0.0
    delta_window = level - ys[0]

    return [
        level,
        alert_cm - level,
        rate_last,
        rate_window,
        delta10,
        delta_window,
        len(valid) / len(past),
        float(len(valid)),
        float(gap),
    ]


def simple_rule_predict(features: Sequence[float], horizon_s: float = 30.0) -> int:
    """Regra simples de comparação (NÃO é IA): extrapola linearmente a
    velocidade da janela e verifica se cruza o alerta dentro do horizonte."""
    level = features[0]
    margin = features[1]
    rate_window = features[3]  # cm/min
    projected_rise = rate_window * horizon_s / 60.0
    return int(projected_rise >= margin and margin > 0 and level is not None)
