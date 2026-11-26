"""Gera um conjunto de leituras SIMULADAS, offline, no mesmo formato do CSV
exportado pelo backend, para DEMONSTRAR o pipeline de ML sem esperar horas
de simulação em tempo real.

Usa exatamente os perfis de cenário do simulador (simulator/simulator.py),
com espaçamento de 5 s entre leituras e timestamps sintéticos. Cada execução
de cenário vira um "ensaio" distinto (trial_id), o que permite separar
treino e teste por ensaio completo.

IMPORTANTE: são dados simulados. Qualquer modelo treinado com eles é uma
demonstração; não representa o comportamento do sensor nem do córrego.

Uso:
    python ml/generate_demo_dataset.py --runs 4 --out data/demo_simulated_readings.csv
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simulator"))
sys.path.insert(0, str(ROOT / "backend"))

import simulator as sim  # noqa: E402
from app.db import READING_COLUMNS  # noqa: E402
from app.logic import classify, rise_rate_cm_min  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=4, help="execuções por cenário")
    ap.add_argument("--duration", type=float, default=180.0, help="s por ensaio")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--attention", type=float, default=8.0)
    ap.add_argument("--alert", type=float, default=12.0)
    ap.add_argument("--ref-distance", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "data" / "demo_simulated_readings.csv"))
    a = ap.parse_args(argv)

    rng = random.Random(a.seed)
    rows = []
    rid = 0
    t_base = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    for run in range(a.runs):
        for sc in sim.SCENARIOS:
            # varia o nível inicial para diversificar os ensaios
            start = rng.uniform(1.0, 6.0)
            dev = sim.Device(f"sim-demo-{run:02d}", a.ref_distance, a.attention, a.alert)
            trial_id = f"demo_{sc}_{run:02d}"
            t0 = t_base + (run * len(sim.SCENARIOS) + list(sim.SCENARIOS).index(sc)) * 10_000
            prev_level = prev_epoch = None
            t = 0.0
            while t <= a.duration:
                level, q = sim.level_profile(sc, t, rng, start, a.alert)
                p = dev.build(level, q, trial_id)
                outage = sc == "outage" and 30 <= (int(t) % 90) < 60
                if not outage:
                    epoch = t0 + t + rng.uniform(0, 0.05)   # jitter de rede
                    rid += 1
                    srv_state = classify(p["level_cm"], p["quality"], a.attention, a.alert)
                    srv_rate = rise_rate_cm_min(prev_level, prev_epoch, p["level_cm"], epoch)
                    if p["quality"] == "ok":
                        prev_level, prev_epoch = p["level_cm"], epoch
                    row = dict(p)
                    row.update({"id": rid, "received_at": datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="milliseconds"),
                                "received_epoch": round(epoch, 3), "server_state": srv_state,
                                "server_rate_cm_min": srv_rate})
                    rows.append([row.get(c) for c in READING_COLUMNS])
                t += a.interval
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(READING_COLUMNS)
        w.writerows(rows)
    print(f"[demo] {len(rows)} leituras SIMULADAS em {len(sim.SCENARIOS) * a.runs} ensaios -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
