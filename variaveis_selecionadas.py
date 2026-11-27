"""Análise posterior aos resultados, sugerida na apresentação da disciplina (27/11/2026): modelos com outros
conjuntos de variáveis, escolhidos pela importância por permutação da RSF de 17 variáveis.

Dois desenhos, nas mesmas 25 partições, com o mesmo pré-processamento e a mesma busca de hiperparâmetros:

1. Conjuntos fixos (sugestão literal): as 5 e as 8 variáveis de maior importância na Figura 1(e).
   SEL5 = bilirrubina, cobre, albumina, estágio, edema; SEL8 = SEL5 + ascite, protrombina, idade
   (= as 5 de Mayo + cobre, estágio e ascite). A importância da Figura 1(e) foi medida nas partições de teste
   da primeira repetição, isto é, nos mesmos 418 pacientes: escolher variáveis por ela e avaliar nesses
   pacientes é seleção com treino e teste (L1.3 de Kapoor e Narayanan). Estes resultados são otimistas.
2. Seleção dentro do treino (versão sem vazamento): em cada partição externa, a importância por permutação
   da RSF de 17 variáveis é medida só no treino (3 partições internas, com os hiperparâmetros que a busca
   oficial escolheu nessa partição), e as k variáveis mais importantes (k = 5 e 8) alimentam um Cox e uma
   RSF, avaliados no teste externo. As variáveis escolhidas em cada partição são gravadas.

A diferença entre os dois desenhos estima o otimismo de escolher variáveis olhando o teste.
Saídas em resultados_sbcas/variaveis_*.csv. Uso: python variaveis_selecionadas.py"""
import time
from collections import Counter

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sksurv.ensemble import RandomSurvivalForest
from sksurv.linear_model import CoxPHSurvivalAnalysis
from sksurv.metrics import concordance_index_ipcw

import sobrevivencia as sv
from experimento import TODAS17
from sobrevivencia import HORIZONTE, REFERENCIA, SEMENTE

R = "resultados_sbcas/"
SEL5 = ["Bilirubin", "Copper", "Albumin", "Stage", "Edema"]
SEL8 = SEL5 + ["Ascites", "Prothrombin", "Age"]
N_PERM = 3
LOG = open(R + "variaveis_log.txt", "a", encoding="utf-8")


def log(*a):
    msg = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(msg, flush=True); LOG.write(msg + "\n"); LOG.flush()


def cox(cols):
    return Pipeline(sv._preproc_cox(cols) + [("m", CoxPHSurvivalAnalysis(alpha=0.0, ties="breslow"))])


def rsf(cols):
    return Pipeline(sv._preproc_arvore(cols) + [("m", RandomSurvivalForest(n_estimators=300, random_state=SEMENTE, n_jobs=-1))])


GRADE_RSF = sv.modelos()[2][3]


def hp_oficial(fold):
    h = pd.read_csv(R + "hiperparametros.csv")
    h = h[(h.Modelo == "RSF, 17 var.") & (h.Fold == fold)].iloc[0]
    mf = h["max_features"]; mf = mf if mf == "sqrt" else float(mf)
    md = None if pd.isna(h["max_depth"]) else int(h["max_depth"])
    return {"m__min_samples_split": int(h["min_samples_split"]), "m__min_samples_leaf": int(h["min_samples_leaf"]),
            "m__max_features": mf, "m__max_depth": md}


def importancia_no_treino(Xtr, ytr, fold):
    """Queda média no C de Uno ao permutar cada variável, medida só dentro do treino da partição externa."""
    rng = np.random.default_rng(SEMENTE + fold)
    quedas = {c: [] for c in TODAS17}
    for tr, va in StratifiedKFold(3, shuffle=True, random_state=SEMENTE + fold).split(Xtr, ytr["event"]):
        m = clone(rsf(TODAS17)).set_params(**hp_oficial(fold)).fit(Xtr.iloc[tr][TODAS17], ytr[tr])
        Xva = Xtr.iloc[va][TODAS17]
        base = concordance_index_ipcw(ytr[tr], ytr[va], sv.predizer(m, Xva)[1], tau=HORIZONTE)[0]
        for c in TODAS17:
            for _ in range(N_PERM):
                Xp = Xva.copy(); Xp[c] = rng.permutation(Xp[c].to_numpy())
                quedas[c].append(base - concordance_index_ipcw(ytr[tr], ytr[va], sv.predizer(m, Xp)[1], tau=HORIZONTE)[0])
    return pd.Series({c: np.mean(v) for c, v in quedas.items()}).sort_values(ascending=False)


def main():
    t0 = time.time()
    df, X, y, origem = sv.preparar("transplante_livre")
    divisoes = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEMENTE).split(X, y["event"]))
    part = pd.read_csv(R + "particoes.csv", index_col=0)
    for k, (tr, te) in enumerate(divisoes):   # as partições têm de ser as oficiais
        assert (part[f"Repetição {k // 5}"].to_numpy()[te] == k % 5).all()
    log("partições conferidas com particoes.csv |", origem)

    fixos = [("Cox, 5 var. (Fig. 1e)", SEL5, cox(SEL5), None, 0),
             ("Cox, 8 var. (Mayo + cobre, estágio, ascite)", SEL8, cox(SEL8), None, 0),
             ("RSF, 5 var. (Fig. 1e)", SEL5, rsf(SEL5), GRADE_RSF, sv.N_CONFIG_RSF),
             ("RSF, 8 var. (Fig. 1e)", SEL8, rsf(SEL8), GRADE_RSF, sv.N_CONFIG_RSF)]
    linhas, oof, hiper, escolhas = [], {}, [], []
    R5 = {n: np.full((5, len(y)), np.nan) for n in
          [f[0] for f in fixos] + ["Cox, 5 var. escolhidas no treino", "Cox, 8 var. escolhidas no treino",
                                   "RSF, 5 var. escolhidas no treino", "RSF, 8 var. escolhidas no treino"]}

    def registrar(nome, k, tr, te, m, cols, hp):
        esc, r5, fs = sv.predizer(m, X.iloc[te][cols])
        R5[nome][k // 5, te] = r5
        linhas.append({"Modelo": nome, "Fold": k, **sv.metricas(y[tr], y[te], r5, fs)})
        hiper.append({"Modelo": nome, "Fold": k, "variáveis": ", ".join(cols), **hp})

    for nome, cols, est, grade, n_config in fixos:
        t1 = time.time()
        for k, (tr, te) in enumerate(divisoes):
            m, hp, _ = sv.ajustar(est, grade, n_config, X.iloc[tr][cols], y[tr], SEMENTE + k)
            registrar(nome, k, tr, te, m, cols, hp)
        c = np.mean([l["C de Uno (5 anos)"] for l in linhas if l["Modelo"] == nome])
        log(f"{nome}: C de Uno médio {c:.3f} ({time.time() - t1:.0f} s)")

    t1 = time.time()
    for k, (tr, te) in enumerate(divisoes):
        imp = importancia_no_treino(X.iloc[tr], y[tr], k)
        escolhas.append({"Fold": k, **{f"posição {i + 1}": v for i, v in enumerate(imp.index)}})
        for kk in (5, 8):
            cols = list(imp.index[:kk])
            m, hp, _ = sv.ajustar(cox(cols), None, 0, X.iloc[tr][cols], y[tr], SEMENTE + k)
            registrar(f"Cox, {kk} var. escolhidas no treino", k, tr, te, m, cols, hp)
            m, hp, _ = sv.ajustar(rsf(cols), GRADE_RSF, sv.N_CONFIG_RSF, X.iloc[tr][cols], y[tr], SEMENTE + k)
            registrar(f"RSF, {kk} var. escolhidas no treino", k, tr, te, m, cols, hp)
        log(f"partição {k}: top 8 no treino = {', '.join(imp.index[:8])} ({time.time() - t1:.0f} s acumulados)")

    folds = pd.DataFrame(linhas)
    oof = pd.DataFrame({n: v.mean(axis=0) for n, v in R5.items()}, index=X.index)
    folds.to_csv(R + "variaveis_folds.csv", index=False)
    oof.to_csv(R + "variaveis_oof_risco5.csv")
    pd.DataFrame(hiper).to_csv(R + "variaveis_hiperparametros.csv", index=False)
    pd.DataFrame(escolhas).to_csv(R + "variaveis_escolhas_por_particao.csv", index=False)
    inferencia(y, folds, oof, escolhas, t0)


def inferencia(y, folds, oof, escolhas, t0):
    """Valor incremental contra a referência; separado para poder ser refeito a partir dos CSVs (--so-inferencia)."""

    # Valor incremental contra a referência oficial (mesmas partições), bootstrap e teste t corrigido
    folds_of = pd.read_csv(R + "folds.csv")
    oof_of = pd.read_csv(R + "oof_risco5.csv", index_col=0)
    todos_folds = pd.concat([folds_of[folds_of.Modelo == REFERENCIA], folds], ignore_index=True)
    todos_oof = pd.concat([oof_of[[REFERENCIA]], oof], axis=1)
    comp = list(oof.columns)
    vi = sv.valor_incremental(y, todos_oof, todos_folds, comp)
    n = len(y); n_te = n / 5; n_tr = n - n_te; q = stats.t.ppf(1 - 0.05 / len(comp) / 2, 24)
    ref = folds_of[folds_of.Modelo == REFERENCIA].set_index("Fold")["C de Uno (5 anos)"]
    tc = []
    for nome in comp:
        d = (folds[folds.Modelo == nome].set_index("Fold")["C de Uno (5 anos)"] - ref).to_numpy()
        ep = np.sqrt((1 / 25 + n_te / n_tr) * d.var(ddof=1))
        tc.append({"Modelo": nome, "Δ médio por partição": d.mean(), "IC Bonferroni inf": d.mean() - q * ep,
                   "IC Bonferroni sup": d.mean() + q * ep})
    vi.to_csv(R + "variaveis_valor_incremental.csv", index=False)
    pd.DataFrame(tc).to_csv(R + "variaveis_valor_incremental_t_corrigido.csv", index=False)
    resumo = folds.groupby("Modelo", sort=False)[["C de Uno (5 anos)", "AUC (5 anos)", "Brier (5 anos)"]].agg(["mean", "std"])
    resumo.to_csv(R + "variaveis_resumo_cv.csv")
    log("\n" + resumo.round(3).to_string())
    log("\n" + vi[vi["Métrica"] == "C de Uno (5 anos)"][["Modelo", "Diferença", "ICBonf_inf", "ICBonf_sup"]].round(4).to_string())
    log("\n" + pd.DataFrame(tc).round(4).to_string())
    contagem = Counter(v for e in escolhas for i, v in e.items() if i != "Fold" and int(i.split()[-1]) <= 5)
    log("vezes no top 5 do treino (25 partições):", dict(contagem.most_common()))
    log(f"FIM em {time.time() - t0:.0f} s")


if __name__ == "__main__":
    import sys
    if "--so-inferencia" in sys.argv:   # refaz só a inferência a partir dos CSVs da validação cruzada
        _, _, y, _ = sv.preparar("transplante_livre")
        esc = pd.read_csv(R + "variaveis_escolhas_por_particao.csv").to_dict("records")
        inferencia(y, pd.read_csv(R + "variaveis_folds.csv"), pd.read_csv(R + "variaveis_oof_risco5.csv", index_col=0),
                   esc, time.time())
    else:
        main()
