"""Configuração do backend.

Tudo pode ser alterado por variável de ambiente (sem editar código) ou pelo
arquivo backend/config.json (opcional). Nenhum valor aqui é segredo.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = PROJECT_DIR / "data"
LOG_DIR = BACKEND_DIR / "logs"
STATIC_DIR = BACKEND_DIR / "static"
ML_MODEL_PATH = PROJECT_DIR / "ml" / "models" / "model.joblib"

_DEFAULTS = {
    # Caminho do banco SQLite
    "db_path": str(DATA_DIR / "nivel.db"),
    # Limiares usados pela CLASSIFICAÇÃO DO SERVIDOR (independente do dispositivo)
    "attention_cm": 8.0,
    "alert_cm": 12.0,
    # Dispositivo é considerado "sem atualização" depois deste tempo sem leituras
    "stale_after_s": 15.0,
    # Horizonte (s) da previsão experimental de ML
    "ml_horizon_s": 30.0,
    # Janela (s) de histórico usada para montar as features do ML
    "ml_window_s": 30.0,
    # Avisos por Telegram (opcional). Token e chat ficam FORA do código:
    # variáveis NIVEL_TELEGRAM_TOKEN / NIVEL_TELEGRAM_CHAT_ID ou o arquivo
    # backend/config.local.json (que não entra no ZIP nem no git).
    "telegram_token": "",
    "telegram_chat_id": "",
    # Envia avisos também de dados simulados (marcados com [SIMULAÇÃO])
    "notify_simulated": True,
    # Intervalo mínimo (s) entre mensagens iguais do mesmo dispositivo
    "notify_cooldown_s": 60.0,
    # Nome do ponto monitorado usado nas mensagens
    "site_name": "bancada (referência: Córrego Segredo)",
}


def _load_file_overrides() -> dict:
    """backend/config.json (configuração comum) e depois
    backend/config.local.json (segredos locais, ex.: token do Telegram)."""
    out: dict = {}
    for name in ("config.json", "config.local.json"):
        p = BACKEND_DIR / name
        if p.exists():
            try:
                out.update(json.loads(p.read_text(encoding="utf-8-sig")))
            except json.JSONDecodeError as exc:  # pragma: no cover
                raise RuntimeError(f"backend/{name} inválido: {exc}") from exc
    return out


def load_settings() -> dict:
    s = dict(_DEFAULTS)
    s.update(_load_file_overrides())
    # Variáveis de ambiente têm prioridade: NIVEL_DB_PATH, NIVEL_ATTENTION_CM, ...
    for key in list(s.keys()):
        env = os.environ.get("NIVEL_" + key.upper())
        if env is not None:
            default = _DEFAULTS[key]
            if isinstance(default, bool):
                s[key] = env.strip().lower() in ("1", "true", "sim", "yes")
            elif isinstance(default, str):
                s[key] = env
            else:
                s[key] = type(default)(env)
    return s


SETTINGS = load_settings()
