"""Regras de classificação calculadas NO SERVIDOR.

Estas são regras de limiar (não é inteligência artificial). O estado
calculado aqui (`server_state`) é armazenado separadamente do estado
informado pelo dispositivo (`device_state`) para que divergências fiquem
visíveis no painel e no CSV.
"""
from __future__ import annotations

from typing import Optional

STATES = ("NORMAL", "ATTENTION", "ALERT", "FAULT")
QUALITIES = ("ok", "no_frame", "bad_checksum", "out_of_range", "timeout", "unstable", "simulated_fault")


def classify(level_cm: Optional[float], quality: str, attention_cm: float, alert_cm: float) -> str:
    """Classifica pelo nível. Leitura sem nível válido => FAULT (nunca 'normal')."""
    if quality != "ok" or level_cm is None:
        return "FAULT"
    if level_cm >= alert_cm:
        return "ALERT"
    if level_cm >= attention_cm:
        return "ATTENTION"
    return "NORMAL"


def rise_rate_cm_min(prev_level: Optional[float], prev_epoch: Optional[float],
                     cur_level: Optional[float], cur_epoch: float) -> Optional[float]:
    """Velocidade (cm/min) entre duas leituras válidas usando o horário de
    RECEBIMENTO no servidor. Retorna None se não houver par válido."""
    if prev_level is None or prev_epoch is None or cur_level is None:
        return None
    dt = cur_epoch - prev_epoch
    if dt <= 0:
        return None
    return (cur_level - prev_level) * 60.0 / dt
