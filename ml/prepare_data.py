"""Preparação dos dados para a tarefa preditiva experimental.

Tarefa: no instante t (uma leitura válida com nível ABAIXO do alerta),
prever se o nível atingirá o limiar de alerta dentro de `horizon_s`.

Regras aplicadas:
  * Features: somente leituras com received_epoch <= t (ml/features.py).
  * Rótulo: 1 se existe leitura válida em (t, t+horizon] com nível >= alerta;
    0 se não existe E há cobertura futura suficiente (última leitura válida
    dentro do horizonte em >= t + horizon*coverage); caso contrário o exemplo
    é EXCLUÍDO (sem observações futuras suficientes, ex.: fim do ensaio ou
    interrupção de envio).
  * Exemplos cujo nível atual já está >= alerta são EXCLUÍDOS: detectar um
    nível já acima do limite é tarefa da regra de limiar, não de previsão.
  * Leituras com falha (quality != ok) não geram exemplo (não há nível), mas
    permanecem no histórico e reduzem a `valid_fraction` das features.
  * Cada exemplo carrega trial_id para a separação treino/teste por ensaio.

Entrada: banco SQLite (padrão data/nivel.db) OU CSV exportado (--csv).
Saída:   ml/data/dataset.csv

Uso:
    python ml/prepare_data.py                          # usa data/nivel.db
    python ml/prepare_data.py --csv data/demo_simulated_readings.csv
    python ml/prepare_data.py --source real            # só leituras reais
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ml.features import FEATURE_NAMES, build_features  # noqa: E402

NUMERIC = {"seq", "uptime_ms", "distance_mm", "level_cm", "rate_cm_min", "received_epoch",
           "server_rate_cm_min", "ref_distance_mm", "attention_cm", "alert_cm"}


def load_rows(db: str | None, csv_path: str | None, source: str | None) -> list[dict]:
    rows: list[dict] = []
    if csv_path:
        with open(csv_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                for k in NUMERIC:
                    if k in r:
                        r[k] = float(r[k]) if r[k] not in ("", None) else None
                rows.append(r)
    else:
        con = sqlite3.connect(db)
        con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute("SELECT * FROM readings ORDER BY received_epoch, boot_session, seq")]
        con.close()
    if source:
        rows = [r for r in rows if r["source"] == source]
    return rows


def build_examples(rows, horizon_s, window_s, alert_cm, coverage=0.8, group_by="trial"):
    groups = defaultdict(list)
    for r in rows:
        key = r.get("trial_id") or None
        if group_by == "boot" or not key:
            key = f"{r['device_id']}@{r['boot_session']}"
        groups[key].append(r)

    examples, stats = [], defaultdict(int)
    for gid, g in groups.items():
        g.sort(key=lambda r: (r["received_epoch"], r["seq"]))
        for i, r in enumerate(g):
            stats["readings"] += 1
            if r["quality"] != "ok" or r["level_cm"] is None:
                stats["skipped_fault"] += 1
                continue
            if r["level_cm"] >= alert_cm:
                stats["skipped_already_above"] += 1
                continue
            t = r["received_epoch"]
            feats = build_features(g[: i + 1], t, alert_cm, window_s)
            if feats is None:
                stats["skipped_no_features"] += 1
                continue
            future = [f for f in g[i + 1:] if t < f["received_epoch"] <= t + horizon_s]
            future_valid = [f for f in future if f["quality"] == "ok" and f["level_cm"] is not None]
            crossed = any(f["level_cm"] >= alert_cm for f in future_valid)
            if crossed:
                label = 1
            else:
                if not future_valid or future_valid[-1]["received_epoch"] < t + horizon_s * coverage:
                    stats["skipped_insufficient_future"] += 1
                    continue
                label = 0
            stats["examples"] += 1
            stats["positives"] += label
            examples.append({"trial_id": gid, "source": r["source"], "device_id": r["device_id"],
                             "t": t, **dict(zip(FEATURE_NAMES, feats)), "label": label})
    return examples, dict(stats), len(groups)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "nivel.db"))
    ap.add_argument("--csv", default=None, help="CSV exportado pelo backend (em vez do banco)")
    ap.add_argument("--source", choices=["real", "simulated"], default=None)
    ap.add_argument("--horizon", type=float, default=30.0)
    ap.add_argument("--window", type=float, default=30.0)
    ap.add_argument("--alert", type=float, default=12.0)
    ap.add_argument("--coverage", type=float, default=0.8)
    ap.add_argument("--group-by", choices=["trial", "boot"], default="trial")
    ap.add_argument("--out", default=str(ROOT / "ml" / "data" / "dataset.csv"))
    a = ap.parse_args(argv)

    rows = load_rows(a.db, a.csv, a.source)
    if not rows:
        print("nenhuma leitura encontrada"); return 1
    ex, stats, ngroups = build_examples(rows, a.horizon, a.window, a.alert, a.coverage, a.group_by)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    cols = ["trial_id", "source", "device_id", "t", *FEATURE_NAMES, "label"]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(ex)
    sources = sorted({r["source"] for r in rows})
    print(f"[prepare] grupos/ensaios: {ngroups}  origens: {sources}")
    for k, v in stats.items():
        print(f"[prepare] {k:28s} {v}")
    print(f"[prepare] dataset -> {out}")
    if sources == ["simulated"]:
        print("[prepare] AVISO: somente dados SIMULADOS. O modelo será apenas demonstração.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
