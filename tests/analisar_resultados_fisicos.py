"""Calcula métricas e gera gráficos a partir das planilhas PREENCHIDAS pela
equipe (não inventa dados: se a planilha estiver vazia, avisa e sai).

Uso:
    python tests/analisar_resultados_fisicos.py --testes data/planilha_testes_fisicos.csv
    python tests/analisar_resultados_fisicos.py --calibracao data/planilha_calibracao.csv
    python tests/analisar_resultados_fisicos.py --testes ... --calibracao ... --out data/resultados

Saídas (em --out):
    metricas_testes.json / .md, erro_por_ensaio.png, nivel_medido_vs_ref.png,
    calibracao.json / .md, calibracao.png
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

NORM = {"ATENCAO": "ATTENTION", "ATENÇÃO": "ATTENTION", "ATTENTION": "ATTENTION", "ALERTA": "ALERT",
        "ALERT": "ALERT", "NORMAL": "NORMAL", "FALHA": "FAULT", "FAULT": "FAULT"}


def md_table(df: pd.DataFrame, index: bool = True) -> str:
    """Tabela Markdown sem dependência extra (tabulate)."""
    if df.empty:
        return "(sem dados)"
    d = df.reset_index() if index else df
    cols = [str(c) for c in d.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, row in d.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row.tolist()) + " |")
    return "\n".join(lines)


def norm_state(s):
    if pd.isna(s):
        return None
    return NORM.get(str(s).strip().upper(), str(s).strip().upper())


def analisar_testes(path: Path, out: Path) -> dict | None:
    df = pd.read_csv(path)
    if df.empty:
        print(f"[testes] {path} está vazia: nada a calcular. Preencha-a durante os ensaios.")
        return None
    df["nivel_ref_regua_cm"] = pd.to_numeric(df["nivel_ref_regua_cm"], errors="coerce")
    df["nivel_medido_cm"] = pd.to_numeric(df["nivel_medido_cm"], errors="coerce")
    df["erro_abs_cm"] = (df["nivel_medido_cm"] - df["nivel_ref_regua_cm"]).abs()
    df["erro_cm"] = df["nivel_medido_cm"] - df["nivel_ref_regua_cm"]
    df["estado_esperado_n"] = df["estado_esperado"].map(norm_state)
    df["estado_observado_n"] = df["estado_observado"].map(norm_state)
    df["estado_ok"] = df["estado_esperado_n"] == df["estado_observado_n"]
    valid = df.dropna(subset=["erro_abs_cm"])

    res = {"linhas": int(len(df)), "linhas_com_medida": int(len(valid)),
           "origens": sorted(df["origem"].dropna().astype(str).unique().tolist())}
    if len(valid):
        res.update({"mae_cm": round(valid["erro_abs_cm"].mean(), 3),
                    "rmse_cm": round(math.sqrt((valid["erro_cm"] ** 2).mean()), 3),
                    "erro_medio_cm_(vies)": round(valid["erro_cm"].mean(), 3),
                    "erro_max_cm": round(valid["erro_abs_cm"].max(), 3)})
    est = df.dropna(subset=["estado_esperado_n", "estado_observado_n"])
    if len(est):
        res["concordancia_estado"] = round(est["estado_ok"].mean(), 4)
        res["n_estados_comparados"] = int(len(est))
        res["confusao_estados"] = pd.crosstab(est["estado_esperado_n"], est["estado_observado_n"]).to_dict()
    por_ensaio = valid.groupby("ensaio")["erro_abs_cm"].agg(["count", "mean", "max"]).round(3)
    res["por_ensaio"] = por_ensaio.to_dict(orient="index")
    por_cenario = valid.groupby("cenario")["erro_abs_cm"].agg(["count", "mean", "max"]).round(3)
    res["por_cenario"] = por_cenario.to_dict(orient="index")

    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "planilha_testes_com_erro.csv", index=False)
    (out / "metricas_testes.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Métricas dos testes físicos (calculadas da planilha preenchida)", ""]
    for k, v in res.items():
        if not isinstance(v, dict):
            md.append(f"- {k}: {v}")
    md += ["", "## Por ensaio (erro absoluto, cm)", "", md_table(por_ensaio),
           "", "## Por cenário", "", md_table(por_cenario)]
    (out / "metricas_testes.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    if len(por_ensaio):
        fig, ax = plt.subplots(figsize=(7, 3.5))
        por_ensaio["mean"].plot.bar(ax=ax, yerr=None, color="#2563eb")
        ax.set_ylabel("erro absoluto médio (cm)"); ax.set_xlabel("ensaio"); ax.set_title("Erro por ensaio")
        fig.tight_layout(); fig.savefig(out / "erro_por_ensaio.png", dpi=130); plt.close(fig)
    if len(valid):
        fig, ax = plt.subplots(figsize=(4.5, 4.5))
        ax.scatter(valid["nivel_ref_regua_cm"], valid["nivel_medido_cm"], s=18, color="#2563eb")
        lim = [0, max(valid["nivel_ref_regua_cm"].max(), valid["nivel_medido_cm"].max()) * 1.1 + 0.1]
        ax.plot(lim, lim, "--", color="#999"); ax.set_xlim(lim); ax.set_ylim(lim)
        ax.set_xlabel("nível de referência (régua, cm)"); ax.set_ylabel("nível medido (cm)")
        ax.set_title("Medido × referência"); fig.tight_layout()
        fig.savefig(out / "nivel_medido_vs_ref.png", dpi=130); plt.close(fig)
    print(f"[testes] {len(valid)} medidas; MAE={res.get('mae_cm')} cm; concordância de estado={res.get('concordancia_estado')}")
    return res


def analisar_calibracao(path: Path, out: Path) -> dict | None:
    df = pd.read_csv(path)
    if df.empty:
        print(f"[calibração] {path} está vazia: nada a calcular.")
        return None
    cols = [c for c in df.columns if c.startswith("leitura")]
    for c in cols + ["altura_ref_cm"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["media_cm"] = df[cols].mean(axis=1)
    df["desvio_cm"] = df[cols].std(axis=1, ddof=0)
    df["erro_cm"] = df["media_cm"] - df["altura_ref_cm"]
    df["erro_abs_cm"] = df["erro_cm"].abs()
    res = {"alturas": int(df["altura_ref_cm"].notna().sum()),
           "mae_cm": round(df["erro_abs_cm"].mean(), 3),
           "vies_medio_cm": round(df["erro_cm"].mean(), 3),
           "desvio_medio_cm_(repetibilidade)": round(df["desvio_cm"].mean(), 3),
           "erro_max_cm": round(df["erro_abs_cm"].max(), 3),
           "tabela": df[["altura_ref_cm", "media_cm", "desvio_cm", "erro_cm"]].round(3).to_dict(orient="records")}
    if res["alturas"] < 5:
        res["aviso"] = "menos de 5 alturas: calibração incompleta segundo o roteiro"
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibracao.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Calibração com régua", "", f"- alturas: {res['alturas']}", f"- MAE: {res['mae_cm']} cm",
          f"- viés médio: {res['vies_medio_cm']} cm (se constante, some-o a REF_DISTANCE_MM×10)",
          f"- repetibilidade (desvio médio): {res['desvio_medio_cm_(repetibilidade)']} cm", "",
          md_table(df[["altura_ref_cm", "media_cm", "desvio_cm", "erro_cm"]].round(3), index=False)]
    if "aviso" in res:
        md.append(f"\n**Aviso:** {res['aviso']}")
    (out / "calibracao.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    ax.errorbar(df["altura_ref_cm"], df["media_cm"], yerr=df["desvio_cm"], fmt="o", color="#2563eb", capsize=3)
    lim = [0, df["altura_ref_cm"].max() * 1.1 + 0.1]
    ax.plot(lim, lim, "--", color="#999"); ax.set_xlabel("altura de referência (cm)"); ax.set_ylabel("média medida (cm)")
    ax.set_title("Calibração"); fig.tight_layout(); fig.savefig(out / "calibracao.png", dpi=130); plt.close(fig)
    print(f"[calibração] {res['alturas']} alturas; MAE={res['mae_cm']} cm; viés={res['vies_medio_cm']} cm")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--testes", default=None)
    ap.add_argument("--calibracao", default=None)
    ap.add_argument("--out", default="data/resultados")
    a = ap.parse_args(argv)
    if not a.testes and not a.calibracao:
        ap.error("informe --testes e/ou --calibracao")
    out = Path(a.out)
    if a.testes:
        analisar_testes(Path(a.testes), out)
    if a.calibracao:
        analisar_calibracao(Path(a.calibracao), out)
    print(f"[ok] saídas em {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
