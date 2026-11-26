"""Antecedência do aviso: quanto tempo ANTES de a água chegar ao ALERTA cada
método avisou. É a medida que mostra se o sistema ajuda as pessoas.

Métodos comparados em cada ensaio:
  * limiar   : alarme comum, avisa quando o nível chega ao alerta
               (antecedência 0 s por definição; é a referência);
  * tendencia: regra simples de extrapolação da velocidade (NÃO é IA);
  * ia       : modelo de ML (probabilidade >= limiar do modelo).

Para cada ensaio:
  * t_alerta = 1ª leitura válida com nível >= alerta (se houver);
  * aviso do método = 1ª leitura ANTES de t_alerta em que o método avisou;
  * antecedência = t_alerta - t_aviso;
  * ensaio SEM chegada ao alerta em que o método avisou = ALARME FALSO.

Uso (raiz do projeto):
    python ml/lead_time.py                      # banco data/nivel.db
    python ml/lead_time.py --csv data/demo_simulated_readings.csv
    python ml/lead_time.py --source real        # só ensaios reais
Gera ml/reports/lead_time.md e ml/reports/lead_time.json.

As funções também são usadas pelo backend (painel de explicação).
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Callable, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ml.features import build_features, simple_rule_predict  # noqa: E402

METHODS = ("tendencia", "ia")


def first_alert_time(rows: Sequence[dict], alert_cm: float) -> Optional[float]:
    for r in rows:
        if r.get("quality") == "ok" and r.get("level_cm") is not None and r["level_cm"] >= alert_cm:
            return r["received_epoch"]
    return None


def trial_lead_time(rows: Sequence[dict], alert_cm: float,
                    warn: dict[str, Callable[[int], bool]]) -> dict:
    """rows ordenadas por tempo. warn[método](i) diz se o método avisou na leitura i."""
    t_alert = first_alert_time(rows, alert_cm)
    first_valid = next((r for r in rows if r.get("quality") == "ok" and r.get("level_cm") is not None), None)
    started_in_alert = bool(first_valid is not None and t_alert is not None
                            and first_valid["received_epoch"] >= t_alert)
    out = {"reached_alert": t_alert is not None, "t_alert": t_alert, "started_in_alert": started_in_alert,
           "t_start": rows[0]["received_epoch"] if rows else None, "methods": {}}
    for name, fn in warn.items():
        t_warn = None
        for i, r in enumerate(rows):
            if t_alert is not None and r["received_epoch"] >= t_alert:
                break
            if fn(i):
                t_warn = r["received_epoch"]
                break
        res = {"warned": t_warn is not None, "t_warn": t_warn}
        if t_alert is not None:
            res["lead_s"] = round(t_alert - t_warn, 1) if t_warn is not None else 0.0
            res["false_alarm"] = False
        else:
            res["lead_s"] = None
            res["false_alarm"] = t_warn is not None
        out["methods"][name] = res
    return out


def replay_warnings(rows: Sequence[dict], alert_cm: float, model_bundle=None,
                    window_s: float = 30.0, horizon_s: float = 30.0) -> dict[str, Callable[[int], bool]]:
    """Recalcula, leitura a leitura, o que a tendência e a IA teriam dito
    usando SÓ o passado (mesmas features do ESP32 e do backend)."""
    feats = [build_features(rows[: i + 1], r["received_epoch"], alert_cm, window_s)
             for i, r in enumerate(rows)]
    rule = [bool(f is not None and f[0] < alert_cm and simple_rule_predict(f, horizon_s)) for f in feats]
    ia = [False] * len(rows)
    if model_bundle is not None:
        thr = model_bundle.get("threshold", 0.5)
        idx = [i for i, f in enumerate(feats) if f is not None and f[0] < alert_cm]
        if idx:
            proba = model_bundle["model"].predict_proba([feats[i] for i in idx])[:, 1]
            for i, p in zip(idx, proba):
                ia[i] = bool(p >= thr)
    warn = {"tendencia": lambda i: rule[i]}
    if model_bundle is not None:
        warn["ia"] = lambda i: ia[i]
    return warn


def summarize(results: Sequence[dict]) -> dict:
    summary = {}
    names = sorted({m for r in results for m in r["methods"]})
    # ensaio que já começa no alerta não tem o que antecipar: fica de fora
    reached = [r for r in results if r["reached_alert"] and not r.get("started_in_alert")]
    not_reached = [r for r in results if not r["reached_alert"]]
    for m in names:
        leads = [r["methods"][m]["lead_s"] for r in reached if m in r["methods"]]
        warned_before = [x for x in leads if x and x > 0]
        summary[m] = {
            "trials_reached_alert": len(reached),
            "warned_before_alert": len(warned_before),
            "lead_mean_s": round(statistics.mean(leads), 1) if leads else None,
            "lead_median_s": round(statistics.median(leads), 1) if leads else None,
            "lead_min_s": round(min(leads), 1) if leads else None,
            "trials_without_alert": len(not_reached),
            "false_alarms": sum(1 for r in not_reached if r["methods"].get(m, {}).get("false_alarm")),
        }
    return summary


def _load(args) -> list[dict]:
    sys.path.insert(0, str(ROOT / "ml"))
    from prepare_data import load_rows  # noqa: E402
    return load_rows(args.db, args.csv, args.source)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "nivel.db"))
    ap.add_argument("--csv", default=None)
    ap.add_argument("--source", choices=["real", "simulated"], default=None)
    ap.add_argument("--alert", type=float, default=12.0)
    ap.add_argument("--model", default=str(ROOT / "ml" / "models" / "model.joblib"))
    ap.add_argument("--only-test", action="store_true", help="só ensaios de teste (split.json)")
    a = ap.parse_args(argv)

    rows = _load(a)
    bundle = None
    if Path(a.model).exists():
        import joblib
        bundle = joblib.load(a.model)
    groups = defaultdict(list)
    for r in rows:
        if r.get("trial_id"):
            groups[r["trial_id"]].append(r)
    if a.only_test:
        split = json.loads((ROOT / "ml" / "models" / "split.json").read_text(encoding="utf-8"))
        groups = {k: v for k, v in groups.items() if k in set(split["test"])}
    if not groups:
        print("nenhum ensaio encontrado (as leituras precisam de trial_id)"); return 1

    results = []
    for tid in sorted(groups):
        g = sorted(groups[tid], key=lambda r: (r["received_epoch"], r["seq"]))
        res = trial_lead_time(g, a.alert, replay_warnings(g, a.alert, bundle))
        res["trial_id"] = tid
        res["source"] = g[0]["source"]
        results.append(res)
    summary = summarize(results)
    sources = sorted({r["source"] for r in results})
    out_dir = ROOT / "ml" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    info = bundle.get("info", {}) if bundle else {}
    (out_dir / "lead_time.json").write_text(json.dumps(
        {"sources": sources, "model": info.get("name"), "data_kind": info.get("data_kind"),
         "summary": summary, "trials": results}, indent=2, ensure_ascii=False), encoding="utf-8")

    nome = {"tendencia": "Regra de tendência (não é IA)", "ia": "IA (modelo de ML)"}
    md = ["# Antecedência do aviso\n",
          f"- Origem dos dados: **{', '.join(sources)}**",
          f"- Modelo: {info.get('name', 'indisponível')} · {info.get('data_kind', '-')}",
          f"- Ensaios: {len(results)} ({summary[next(iter(summary))]['trials_reached_alert']} subiram até o alerta; "
          f"{sum(1 for r in results if r.get('started_in_alert'))} já começaram no alerta e ficaram de fora)",
          f"- Ensaios usados: {'só os de TESTE (não vistos no treino)' if a.only_test else 'todos (inclui os usados no treino da IA)'}\n",
          "Referência: o alarme comum por limiar avisa só quando o nível chega ao alerta (0 s).\n",
          "| Método | Avisou antes | Antecedência média | Mediana | Mínima | Alarmes falsos |",
          "|---|---|---|---|---|---|"]
    for m, s in summary.items():
        md.append(f"| {nome.get(m, m)} | {s['warned_before_alert']} de {s['trials_reached_alert']} | "
                  f"{s['lead_mean_s']} s | {s['lead_median_s']} s | {s['lead_min_s']} s | "
                  f"{s['false_alarms']} em {s['trials_without_alert']} ensaios sem alerta |")
    if sources == ["simulated"]:
        md += ["", "**ATENÇÃO:** dados SIMULADOS. Estes números demonstram o método de avaliação; "
                   "não são resultados da bancada. Repita com `--source real` depois dos ensaios físicos."]
    (out_dir / "lead_time.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
