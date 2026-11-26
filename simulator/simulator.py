"""Simulador de dispositivo: envia ao backend o MESMO JSON que o ESP32.

Serve para testar o fluxo completo (API -> banco -> painel -> ML) SEM o
ESP32. Isto NÃO valida fisicamente o sensor: todos os registros vão com
source="simulated" e o painel mostra "MODO SIMULADO".

Uso (venv ativado, na raiz do projeto):
    python simulator/simulator.py --scenario slow_rise
    python simulator/simulator.py --scenario fast_rise --duration 90 --interval 5
    python simulator/simulator.py --all --duration 120 --interval 5   # todos os cenários
    python simulator/simulator.py --list

Cenários: stable, slow_rise, fast_rise, fall, noise, sensor_fault, outage.
Só usa a biblioteca padrão do Python (urllib), sem dependências extras.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
import urllib.error
import urllib.request
import uuid

SCENARIOS = {
    "stable":       "nível estável em torno de um valor",
    "slow_rise":    "subida lenta e contínua (~1,5 cm/min)",
    "fast_rise":    "subida rápida (~8 cm/min) até o alerta",
    "fall":         "descida a partir de um nível alto",
    "noise":        "nível estável com ruído de medição e leituras isoladas fora da faixa",
    "sensor_fault": "subida lenta com trechos de falha de leitura (sem quadro / checksum)",
    "outage":       "subida lenta com interrupção de envio (o dispositivo mede mas não envia)",
}

QUALITY_OK = "ok"


class Device:
    """Imita o firmware: nível -> distância, checagem de faixa, classificação,
    velocidade com tempo real entre leituras válidas e sequência/boot."""

    def __init__(self, device_id, ref_mm, attention, alert, min_mm=30, tol_mm=20):
        self.device_id = device_id
        self.boot_session = "%08x" % random.getrandbits(32)
        self.seq = 0
        self.t0 = time.monotonic()
        self.ref_mm, self.attention, self.alert = ref_mm, attention, alert
        self.min_mm, self.tol_mm = min_mm, tol_mm
        self.prev_level = None
        self.prev_t = None
        self.state = "FAULT"
        self.bad_streak = 0

    def uptime_ms(self):
        return int((time.monotonic() - self.t0) * 1000)

    def classify(self, level):
        if level >= self.alert:
            return "ALERT"
        if level >= self.attention:
            return "ATTENTION"
        return "NORMAL"

    def build(self, true_level_cm, quality=QUALITY_OK, trial_id=None):
        self.seq += 1
        now = time.monotonic()
        payload = {
            "device_id": self.device_id, "boot_session": self.boot_session, "trial_id": trial_id,
            "seq": self.seq, "uptime_ms": self.uptime_ms(), "distance_mm": None, "level_cm": None,
            "rate_cm_min": None, "quality": quality, "device_state": "FAULT", "source": "simulated",
            "firmware": "sim-1.0.0", "ref_distance_mm": self.ref_mm, "attention_cm": self.attention,
            "alert_cm": self.alert, "frames_ok": 0, "frames_bad": 0, "rssi": -55,
        }
        if quality == QUALITY_OK:
            distance = int(round(self.ref_mm - true_level_cm * 10))
            if distance < self.min_mm or distance > self.ref_mm + self.tol_mm:
                quality = "out_of_range"
        if quality == QUALITY_OK:
            level = (self.ref_mm - distance) / 10.0
            rate = None
            if self.prev_level is not None and now > self.prev_t:
                rate = (level - self.prev_level) * 60.0 / (now - self.prev_t)
            self.prev_level, self.prev_t = level, now
            self.bad_streak = 0
            self.state = self.classify(level)
            payload.update({"distance_mm": distance, "level_cm": round(level, 1),
                            "rate_cm_min": None if rate is None else round(rate, 2),
                            "device_state": self.state, "frames_ok": 3, "frames_bad": 0})
        else:
            self.bad_streak += 1
            if self.bad_streak >= 2 or self.prev_level is None:
                self.state = "FAULT"
            payload.update({"quality": quality, "device_state": self.state,
                            "frames_ok": 0, "frames_bad": 2 if quality == "bad_checksum" else 0})
        return payload


def level_profile(scenario, t, rng, start_level, alert):
    """Nível verdadeiro (cm) no instante t (s) e qualidade da leitura."""
    q = QUALITY_OK
    if scenario == "stable":
        level = start_level + rng.gauss(0, 0.05)
    elif scenario == "slow_rise":
        level = start_level + 1.5 * t / 60.0 + rng.gauss(0, 0.05)
    elif scenario == "fast_rise":
        level = start_level + 8.0 * t / 60.0 + rng.gauss(0, 0.08)
    elif scenario == "fall":
        level = max(0.5, (alert + 3.0) - 3.0 * t / 60.0) + rng.gauss(0, 0.05)
    elif scenario == "noise":
        level = start_level + rng.gauss(0, 0.6)
        if rng.random() < 0.08:
            q = "out_of_range"
    elif scenario == "sensor_fault":
        level = start_level + 1.5 * t / 60.0
        phase = int(t) % 60
        if 25 <= phase < 40:
            q = rng.choice(["no_frame", "bad_checksum"])
    elif scenario == "outage":
        level = start_level + 1.5 * t / 60.0 + rng.gauss(0, 0.05)
    else:
        raise ValueError(scenario)
    return max(-0.5, level), q


def post(url, payload, timeout=3.0):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode())


def create_trial(base, name, scenario):
    status, body = post(base + "/api/trials",
                        {"name": name, "scenario": scenario, "source": "simulated",
                         "notes": "gerado pelo simulador; dados NÃO são medições físicas"})
    return body["trial"]["id"]


def end_trial(base, tid):
    try:
        post(base + f"/api/trials/{tid}/end", {})
    except urllib.error.HTTPError:
        pass


def run_scenario(args, scenario, rng):
    base = args.url.rstrip("/")
    dev = Device(args.device_id, args.ref_distance, args.attention, args.alert)
    trial_id = None
    if not args.no_trial:
        trial_id = create_trial(base, f"{args.trial_prefix}{scenario}", scenario)
        print(f"[sim] ensaio {trial_id} criado para cenário '{scenario}' (SIMULADO)")
    print(f"[sim] device={dev.device_id} boot={dev.boot_session} intervalo={args.interval}s duração={args.duration}s")
    t_start = time.monotonic()
    sent = skipped = failed = 0
    while True:
        t = time.monotonic() - t_start
        if t > args.duration:
            break
        level, q = level_profile(scenario, t, rng, args.start_level, args.alert)
        payload = dev.build(level, q, trial_id)
        outage = scenario == "outage" and 30 <= (int(t) % 90) < 60
        if outage:
            skipped += 1
            print(f"[sim] t={t:5.1f}s seq={payload['seq']} nível={level:5.2f} cm  (INTERRUPÇÃO DE ENVIO: medido, não enviado)")
        else:
            try:
                st, body = post(base + "/api/readings", payload)
                sent += 1
                print(f"[sim] t={t:5.1f}s seq={payload['seq']} dist={payload['distance_mm']} nível={payload['level_cm']} "
                      f"q={payload['quality']} disp={payload['device_state']} -> HTTP {st} srv={body.get('server_state')}")
            except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                failed += 1
                print(f"[sim] t={t:5.1f}s seq={payload['seq']} ERRO de envio: {exc} (continua medindo)")
        time.sleep(args.interval)
    if trial_id:
        end_trial(base, trial_id)
    print(f"[sim] fim '{scenario}': enviados={sent} não enviados={skipped} falhas={failed}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--scenario", choices=sorted(SCENARIOS), default="slow_rise")
    ap.add_argument("--all", action="store_true", help="executa todos os cenários em sequência")
    ap.add_argument("--list", action="store_true", help="lista os cenários e sai")
    ap.add_argument("--device-id", default="sim-01")
    ap.add_argument("--interval", type=float, default=5.0, help="segundos entre leituras (ESP32 usa 5)")
    ap.add_argument("--duration", type=float, default=120.0, help="segundos por cenário")
    ap.add_argument("--ref-distance", type=int, default=300, help="mm sensor->fundo")
    ap.add_argument("--start-level", type=float, default=3.0, help="nível inicial (cm)")
    ap.add_argument("--attention", type=float, default=8.0)
    ap.add_argument("--alert", type=float, default=12.0)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--no-trial", action="store_true", help="não cria ensaio (usa o ativo)")
    ap.add_argument("--trial-prefix", default="sim ")
    args = ap.parse_args(argv)
    if args.list:
        for k, v in SCENARIOS.items():
            print(f"{k:13s} {v}")
        return 0
    rng = random.Random(args.seed)
    scenarios = list(SCENARIOS) if args.all else [args.scenario]
    try:
        for sc in scenarios:
            run_scenario(args, sc, rng)
    except KeyboardInterrupt:
        print("\n[sim] interrompido pelo usuário")
    except urllib.error.URLError as exc:
        print(f"[sim] backend inacessível em {args.url}: {exc}. Inicie o backend primeiro.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
