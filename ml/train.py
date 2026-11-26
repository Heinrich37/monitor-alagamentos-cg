"""Treinamento do modelo experimental.

Separação treino/teste POR ENSAIO COMPLETO: um ensaio inteiro vai para
treino ou para teste, nunca os dois. A lista de ensaios de teste é salva em
ml/models/split.json e reutilizada por evaluate.py.

Modelo padrão: StandardScaler + LogisticRegression (class_weight=balanced).
Alternativa: --model rf (RandomForest).

Uso:
    python ml/train.py                       # usa ml/data/dataset.csv
    python ml/train.py --test-fraction 0.3 --model rf
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent


def _rel(path):
    """Caminho relativo ao projeto (não grava pastas do computador no arquivo)."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).name
sys.path.insert(0, str(ROOT))
from ml.features import FEATURE_NAMES  # noqa: E402

MODELS_DIR = ROOT / "ml" / "models"


def split_by_trial(df: pd.DataFrame, test_fraction: float, seed: int):
    """Sorteia ensaios inteiros para teste, tentando manter ensaios com
    positivos nos dois lados."""
    rng = random.Random(seed)
    per_trial = df.groupby("trial_id")["label"].max()
    pos = sorted(per_trial[per_trial == 1].index.tolist())
    neg = sorted(per_trial[per_trial == 0].index.tolist())
    rng.shuffle(pos); rng.shuffle(neg)
    n_pos_test = max(1, round(len(pos) * test_fraction)) if len(pos) >= 2 else 0
    n_neg_test = max(1, round(len(neg) * test_fraction)) if len(neg) >= 2 else 0
    test = set(pos[:n_pos_test] + neg[:n_neg_test])
    return sorted(set(per_trial.index) - test), sorted(test)


def validity_report(df, train_trials, test_trials) -> dict:
    reasons = []
    sources = sorted(df["source"].unique().tolist())
    if sources == ["simulated"]:
        reasons.append("apenas dados simulados: modelo é demonstração, não validação")
    if len(train_trials) < 4 or len(test_trials) < 2:
        reasons.append(f"poucos ensaios (treino={len(train_trials)}, teste={len(test_trials)})")
    pos_test = int(df[df.trial_id.isin(test_trials)]["label"].sum())
    pos_train = int(df[df.trial_id.isin(train_trials)]["label"].sum())
    if pos_train < 20 or pos_test < 10:
        reasons.append(f"poucos exemplos positivos (treino={pos_train}, teste={pos_test})")
    n_scen = df["trial_id"].str.replace(r"_\d+$", "", regex=True).nunique()
    if n_scen < 3:
        reasons.append("pouca diversidade de cenários")
    return {"evaluation_valid": len(reasons) == 0, "reasons": reasons, "sources": sources,
            "positives_train": pos_train, "positives_test": pos_test}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(ROOT / "ml" / "data" / "dataset.csv"))
    ap.add_argument("--model", choices=["logreg", "rf"], default="logreg")
    ap.add_argument("--test-fraction", type=float, default=0.3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--horizon", type=float, default=30.0)
    a = ap.parse_args(argv)

    df = pd.read_csv(a.dataset)
    if df.empty:
        print("dataset vazio; rode prepare_data.py antes"); return 1
    train_trials, test_trials = split_by_trial(df, a.test_fraction, a.seed)
    tr = df[df.trial_id.isin(train_trials)]
    X, y = tr[FEATURE_NAMES].values, tr["label"].values
    if len(set(y)) < 2:
        print("treino sem as duas classes; colete mais ensaios (com e sem cruzamento)"); return 1

    if a.model == "logreg":
        clf = Pipeline([("scaler", StandardScaler()),
                        ("clf", LogisticRegression(class_weight="balanced", max_iter=1000))])
    else:
        clf = RandomForestClassifier(n_estimators=200, max_depth=6, class_weight="balanced",
                                     random_state=a.seed)
    clf.fit(X, y)

    validity = validity_report(df, train_trials, test_trials)
    data_kind = ("demonstração com dados simulados" if validity["sources"] == ["simulated"]
                 else "dados reais" if validity["sources"] == ["real"] else "dados reais + simulados")
    info = {"name": f"{a.model} (alerta em {a.horizon:.0f} s)", "data_kind": data_kind,
            "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "n_train": int(len(tr)), "n_test": int(len(df) - len(tr)),
            "trials_train": train_trials, "trials_test": test_trials,
            "horizon_s": a.horizon, "feature_names": FEATURE_NAMES, **validity}
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": clf, "feature_names": FEATURE_NAMES, "threshold": a.threshold, "info": info},
                MODELS_DIR / "model.joblib")
    (MODELS_DIR / "split.json").write_text(json.dumps(
        {"train": train_trials, "test": test_trials, "dataset": _rel(a.dataset)}, indent=2), encoding="utf-8")
    print(f"[train] modelo: {info['name']} · {data_kind}")
    print(f"[train] ensaios treino={len(train_trials)} teste={len(test_trials)} · exemplos treino={len(tr)}")
    print(f"[train] salvo em {MODELS_DIR / 'model.joblib'}")
    if not validity["evaluation_valid"]:
        print("[train] AVALIAÇÃO AINDA NÃO É VÁLIDA:")
        for r in validity["reasons"]:
            print("   -", r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
