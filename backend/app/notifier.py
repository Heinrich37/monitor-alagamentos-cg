"""Avisos para pessoas por Telegram (gratuito, opcional).

Quando envia: só quando o NÍVEL DE AVISO de um dispositivo muda para algo
que importa às pessoas (pré-alerta, alerta, falha) ou quando volta ao normal
depois disso. Para não encher o grupo de mensagens:
  * alerta e pré-alerta saem na hora (cada segundo conta);
  * falha só depois de 2 leituras seguidas com falha (uma leitura ruim
    isolada não é avaria);
  * "voltou ao normal" só depois de 3 leituras normais seguidas;
  * mensagem do mesmo tipo só se repete depois de `notify_cooldown_s`.

Configuração (nunca no código):
  backend/config.local.json  ->  {"telegram_token": "...", "telegram_chat_id": "..."}
  ou variáveis NIVEL_TELEGRAM_TOKEN e NIVEL_TELEGRAM_CHAT_ID.
Sem token, nada é enviado e o painel mostra "Telegram desativado"; o resto
do sistema funciona igual. O envio roda em segundo plano: se a internet
cair, a leitura continua sendo registrada normalmente.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from typing import Callable, Optional

from .advisor import people_message

log = logging.getLogger("nivel.notify")

NOTIFY_LEVELS = {"pre_alerta", "alerta", "falha"}
CONFIRM_READINGS = {"falha": 2, "normal": 3}   # leituras seguidas antes de avisar


def telegram_sender(token: str, chat_id: str, timeout: float = 8.0) -> Callable[[str], None]:
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    def send(text: str) -> None:
        data = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if not body.get("ok"):
                raise RuntimeError(body.get("description", "erro do Telegram"))
    return send


class Notifier:
    def __init__(self, settings: dict, sender: Optional[Callable[[str], None]] = None,
                 background: bool = True):
        self.settings = settings
        token, chat = settings.get("telegram_token", ""), settings.get("telegram_chat_id", "")
        self.enabled = bool(sender) or bool(token and chat)
        self._send = sender or (telegram_sender(token, chat) if self.enabled else None)
        self._background = background
        self._last_level: dict[str, str] = {}
        self._streak: dict[str, int] = {}
        self._notified: dict[str, str] = {}
        self._last_sent: dict[tuple[str, str], float] = {}
        self._log: deque = deque(maxlen=50)
        self._lock = threading.Lock()

    # -------------------------------------------------------------- status
    def status(self) -> dict:
        return {"enabled": self.enabled, "channel": "Telegram",
                "how_to_enable": None if self.enabled else
                "crie backend/config.local.json com telegram_token e telegram_chat_id (ver docs/09)",
                "recent": list(self._log)[::-1]}

    # --------------------------------------------------------------- envio
    def _record(self, device_id: str, level: str, text: str, result: str) -> None:
        with self._lock:
            self._log.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "device_id": device_id,
                              "level": level, "text": text, "result": result})

    def _deliver(self, device_id: str, level: str, text: str) -> None:
        def run():
            try:
                self._send(text)
                self._record(device_id, level, text, "enviado")
                log.info("aviso enviado (%s, %s)", device_id, level)
            except (urllib.error.URLError, OSError, RuntimeError, ValueError) as exc:
                self._record(device_id, level, text, f"falhou: {exc}")
                log.warning("falha ao enviar aviso: %s", exc)
        if self._background:
            threading.Thread(target=run, daemon=True).start()
        else:
            run()

    def handle(self, device_id: str, advice: dict, source: str) -> Optional[str]:
        """Chamado a cada leitura. Retorna o texto se decidiu avisar."""
        level = advice["level"]
        prev = self._last_level.get(device_id)
        self._last_level[device_id] = level
        self._streak[device_id] = self._streak.get(device_id, 0) + 1 if level == prev else 1
        if self._streak[device_id] < CONFIRM_READINGS.get(level, 1):
            return None
        notified = self._notified.get(device_id)
        important = level in NOTIFY_LEVELS and level != notified
        recovered = level == "normal" and notified in NOTIFY_LEVELS
        if not (important or recovered):
            return None
        self._notified[device_id] = level
        simulated = source == "simulated"
        text = people_message(advice, self.settings.get("site_name", "ponto monitorado"), simulated)
        if simulated and not self.settings.get("notify_simulated", True):
            self._record(device_id, level, text, "não enviado: dados simulados")
            return None
        now = time.time()
        key = (device_id, level)
        if now - self._last_sent.get(key, 0.0) < float(self.settings.get("notify_cooldown_s", 60.0)):
            self._record(device_id, level, text, "não enviado: repetido há pouco tempo")
            return None
        self._last_sent[key] = now
        if not self.enabled:
            self._record(device_id, level, text, "não enviado: Telegram desativado")
            return text
        self._deliver(device_id, level, text)
        return text

    def send_test(self) -> dict:
        text = ("✅ Teste do monitor de nível (protótipo de bancada). "
                "Se você recebeu esta mensagem, os avisos estão funcionando.")
        if not self.enabled:
            return {"ok": False, "error": "Telegram desativado (falta token/chat_id)"}
        try:
            self._send(text)
            self._record("-", "teste", text, "enviado")
            return {"ok": True}
        except (urllib.error.URLError, OSError, RuntimeError, ValueError) as exc:
            self._record("-", "teste", text, f"falhou: {exc}")
            return {"ok": False, "error": str(exc)}
