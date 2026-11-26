"""Transforma números em um aviso em linguagem simples, para pessoas.

Níveis de aviso (do mais grave ao mais leve):
  falha        o sensor não está medindo de forma confiável
  sem_dados    o ponto parou de enviar (pode ser rede ou energia)
  alerta       a água chegou ao limite de alerta
  pre_alerta   ainda abaixo do alerta, mas a previsão indica que vai chegar
  atencao      acima do limite de atenção
  normal       abaixo dos limites e sem tendência de chegar ao alerta

O pré-alerta vem da PREVISÃO (IA no ESP32 ou no servidor). Os limites de
atenção/alerta são regras fixas de limiar, não IA.
"""
from __future__ import annotations

from typing import Optional

LEVELS = ("falha", "sem_dados", "alerta", "pre_alerta", "atencao", "normal")

TITLES = {
    "falha": "Sensor sem leitura confiável",
    "sem_dados": "Ponto sem atualização",
    "alerta": "ALERTA: água no nível de alerta",
    "pre_alerta": "PRÉ-ALERTA: água subindo rápido",
    "atencao": "Atenção: nível elevado",
    "normal": "Nível normal",
}

ACTIONS = {
    "falha": "Não use este ponto para decidir se é seguro. Verifique o sensor.",
    "sem_dados": "Não use este ponto para decidir se é seguro até voltar a atualizar.",
    "alerta": "Evite atravessar ruas e passagens alagáveis perto do córrego.",
    "pre_alerta": "Prepare-se: evite se aproximar do córrego e de passagens baixas.",
    "atencao": "Acompanhe. Se continuar subindo, o próximo passo é o alerta.",
    "normal": "Nenhuma ação necessária.",
}


def _cm(v: float) -> str:
    """Número em cm com vírgula decimal (pt-BR)."""
    return f"{v:.1f}".replace(".", ",")


def _fmt_time(seconds: Optional[float]) -> Optional[str]:
    if seconds is None:
        return None
    s = int(round(seconds))
    if s < 60:
        return f"cerca de {max(s, 5)} segundos"
    m = round(s / 60)
    return "cerca de 1 minuto" if m == 1 else f"cerca de {m} minutos"


def assess(last: Optional[dict], prediction: Optional[dict], stale: bool,
           thresholds: dict) -> dict:
    """Decide o nível de aviso e escreve a mensagem para pessoas."""
    if not last:
        return {"level": "sem_dados", "title": "Sem dados", "message": "Nenhuma leitura recebida ainda.",
                "action": ACTIONS["sem_dados"], "source": None, "basis": []}
    basis = []
    pred = prediction or {}
    if stale:
        level = "sem_dados"
        msg = "O ponto de monitoramento parou de enviar leituras."
    elif last.get("quality") != "ok" or last.get("server_state") == "FAULT":
        level = "falha"
        msg = "O sensor não conseguiu medir a água de forma confiável."
        basis.append(f"qualidade da leitura: {last.get('quality')}")
    elif last.get("server_state") == "ALERT":
        level = "alerta"
        msg = f"A água chegou a {_cm(last['level_cm'])} cm (alerta a partir de {thresholds['alert_cm']:.0f} cm)."
        basis.append("limite fixo de nível")
    else:
        device_pre = bool(last.get("prealert"))
        server_pre = bool(pred.get("prealert"))
        if device_pre or server_pre:
            level = "pre_alerta"
            eta = last.get("eta_s") if last.get("eta_s") is not None else pred.get("eta_s")
            when = _fmt_time(eta)
            msg = (f"A água está subindo rápido ({_cm(last['level_cm'])} cm agora). "
                   + (f"Alerta previsto em {when}." if when else "A previsão indica que deve chegar ao alerta em breve."))
            if device_pre:
                basis.append(f"IA no ESP32: {100 * (last.get('device_prob') or 0):.0f}% de chance em 30 s")
            if server_pre:
                basis.append(f"IA no servidor: {100 * pred['probability']:.0f}% de chance em 30 s")
            if eta is not None:
                basis.append("tempo estimado pela velocidade da subida")
        elif last.get("server_state") == "ATTENTION":
            level = "atencao"
            msg = f"A água está em {_cm(last['level_cm'])} cm, acima do limite de atenção ({thresholds['attention_cm']:.0f} cm)."
            basis.append("limite fixo de nível")
        else:
            level = "normal"
            msg = f"A água está em {_cm(last['level_cm'])} cm, abaixo dos limites."
    return {"level": level, "title": TITLES[level], "message": msg, "action": ACTIONS[level],
            "source": last.get("source"), "basis": basis}


def people_message(advice: dict, site_name: str, simulated: bool) -> str:
    """Texto curto para mensagem (Telegram)."""
    icon = {"falha": "⚠️", "sem_dados": "⚠️", "alerta": "🔴", "pre_alerta": "🟠",
            "atencao": "🟡", "normal": "🟢"}.get(advice["level"], "")
    prefix = "[SIMULAÇÃO - não é medição real] " if simulated else ""
    return (f"{prefix}{icon} {advice['title']}\n"
            f"Ponto: {site_name}\n"
            f"{advice['message']}\n"
            f"{advice['action']}\n"
            f"(protótipo acadêmico de bancada; não substitui a Defesa Civil)")
