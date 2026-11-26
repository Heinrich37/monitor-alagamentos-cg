"""Avaliação do modelo nos ENSAIOS DE TESTE (nunca vistos no treino) e
comparação com uma regra simples de extrapolação linear (não é IA).

Gera:
  ml/reports/metrics.json
  ml/reports/metrics.md
  ml/reports/confusion_matrix.png

Uso:
    python ml/evaluate.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,  # noqa: E402
                             precision_score, recall_score, roc_auc_score)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ml.features import FEATURE_NAMES, simple_rule_predict  # noqa: E402

REPORTS = ROOT / "ml" / "reports"


def metrics(y, yhat, proba=None) -> dict:
    cm = confusion_matrix(y, yhat, labels=[0, 1])
    out = {"n": int(len(y)), "positives": int(sum(y)),
           "accuracy": round(accuracy_score(y, yhat), 4),
           "precision": round(precision_score(y, yhat, zero_division=0), 4),
           "recall": round(recall_score(y, yhat, zero_division=0), 4),
           "f1": round(f1_score(y, yhat, zero_division=0), 4),
           "confusion_matrix": {"tn": int(cm[0, 0]), "fp": int(cm[0, 1]), "fn": int(cm[1, 0]), "tp": int(cm[1, 1])}}
    if proba is not None and len(set(y)) == 2:
        out["roc_auc"] = round(roc_auc_score(y, proba), 4)
    return out


def plot_cm(cm_model, cm_rule, path):
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.6))
    for ax, cm, title in zip(axes, (cm_model, cm_rule), ("Modelo ML", "Regra simples")):
        m = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
        ax.imshow(m, cmap="Blues")
        for (i, j), v in np.ndenumerate(m):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=12)
        ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
        ax.set_xticklabels(["prev. não", "prev. sim"]); ax.set_yticklabels(["real não", "real sim"])
        ax.set_title(title)
    fig.suptitle("Atingirá o alerta no horizonte? (ensaios de teste)")
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(ROOT / "ml" / "data" / "dataset.csv"))
    ap.add_argument("--model", default=str(ROOT / "ml" / "models" / "model.joblib"))
    ap.add_argument("--split", default=str(ROOT / "ml" / "models" / "split.json"))
    a = ap.parse_args(argv)

    bundle = joblib.load(a.model)
    split = json.loads(Path(a.split).read_text(encoding="utf-8"))
    df = pd.read_csv(a.dataset)
    te = df[df.trial_id.isin(split["test"])]
    if te.empty:
        print("sem ensaios de teste no dataset"); return 1
    X, y = te[FEATURE_NAMES].values, te["label"].values
    proba = bundle["model"].predict_proba(X)[:, 1]
    yhat = (proba >= bundle.get("threshold", 0.5)).astype(int)
    rule = np.array([simple_rule_predict(f, bundle["info"]["horizon_s"]) for f in X])

    m_model = metrics(y, yhat, proba)
    m_rule = metrics(y, rule)
    info = bundle["info"]
    REPORTS.mkdir(parents=True, exist_ok=True)
    report = {"model_info": info, "test_trials": split["test"], "model": m_model, "simple_rule": m_rule,
              "evaluation_valid": info.get("evaluation_valid"), "reasons": info.get("reasons", [])}
    (REPORTS / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    plot_cm(m_model["confusion_matrix"], m_rule["confusion_matrix"], REPORTS / "confusion_matrix.png")

    md = [f"# Avaliação do modelo experimental\n",
          f"- Modelo: **{info['name']}** — {info['data_kind']}",
          f"- Treinado em: {info['trained_at']}",
          f"- Ensaios de treino: {len(info['trials_train'])} · ensaios de teste: {len(split['test'])}",
          f"- Exemplos de teste: {m_model['n']} (positivos: {m_model['positives']})\n",
          "| Métrica | Modelo ML | Regra simples |", "|---|---|---|"]
    for k in ("accuracy", "precision", "recall", "f1"):
        md.append(f"| {k} | {m_model[k]} | {m_rule[k]} |")
    if "roc_auc" in m_model:
        md.append(f"| roc_auc | {m_model['roc_auc']} | — |")
    cm = m_model["confusion_matrix"]; cr = m_rule["confusion_matrix"]
    md += ["", "Matriz de confusão (modelo): TN={tn} FP={fp} FN={fn} TP={tp}".format(**cm),
           "Matriz de confusão (regra):  TN={tn} FP={fp} FN={fn} TP={tp}".format(**cr), ""]
    if info.get("evaluation_valid"):
        md.append("Avaliação considerada válida pelos critérios mínimos do projeto (ver train.py).")
    else:
        md.append("**A AVALIAÇÃO AINDA NÃO É VÁLIDA** pelos critérios do projeto:")
        md += [f"- {r}" for r in info.get("reasons", [])]
    (REPORTS / "metrics.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n".join(md))
    print(f"\n[evaluate] relatórios em {REPORTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
