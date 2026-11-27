"""Avaliação "tradicional" pedida na apresentação (27/11/2026): curva ROC em 5 anos e matriz de confusão.

Descritiva, sobre as predições agregadas fora da partição (resultados_sbcas/oof_risco5.csv); não entra no plano.
- Curva ROC dependente do tempo (cumulativa/dinâmica) em 5 anos: casos = evento até 5 anos, pesados por 1/G(T-);
  controles = sem evento até 5 anos e acompanhados além de 5 anos; G = Kaplan-Meier da censura (Uno et al., 2007).
  A área sob essa curva é a AUC em 5 anos.
- Matriz de confusão no limiar de risco de 30% em 5 anos, em duas versões: (i) corrigida pela censura (contagens
  ponderadas, em pacientes equivalentes) e (ii) só com quem tem desfecho conhecido em 5 anos (exclui os censurados
  antes de 5 anos: seleção pelo desfecho, viés declarado).
Uso: python avaliacao_tradicional.py"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sksurv.nonparametric import kaplan_meier_estimator

import sobrevivencia as sv
from sobrevivencia import HORIZONTE, REFERENCIA

R = "resultados_sbcas/"
ORDEM = [REFERENCIA, "Cox penalizado, 17 var.", "RSF, 5 var.", "RSF, 17 var."]
CORES = dict(zip(ORDEM, ["#1f4e79", "#7fa7d0", "#c0504d", "#e6a19e"]))
LIMIAR = 0.30


def pesos(y):
    """Peso de cada paciente: casos 1/G(T-), controles 1/G(5 anos), censurados antes de 5 anos 0."""
    t, ev = y["time"], y["event"]
    tc, gc = kaplan_meier_estimator(~ev, t)            # censura como "evento"
    G = lambda s: np.interp(s, tc, gc, left=1.0)
    caso = ev & (t <= HORIZONTE)
    controle = t > HORIZONTE
    w = np.zeros(len(t))
    w[caso] = 1 / np.maximum(G(t[caso] - 1e-9), 1e-12)
    w[controle] = 1 / G(HORIZONTE)
    return caso, controle, w


def roc(r, caso, controle, w):
    lim = np.r_[np.inf, np.sort(np.unique(r))[::-1]]
    sens = np.array([w[caso & (r >= c)].sum() / w[caso].sum() for c in lim])
    fpr = np.array([(controle & (r >= c)).sum() / controle.sum() for c in lim])
    return fpr, sens, np.trapezoid(sens, fpr)


def matriz(r, caso, controle, w, ponderada):
    p = r >= LIMIAR
    peso = w if ponderada else (caso | controle).astype(float)
    vp, fn = peso[caso & p].sum(), peso[caso & ~p].sum()
    fp, vn = peso[controle & p].sum(), peso[controle & ~p].sum()
    return vp, fn, fp, vn


def main():
    df, X, y, _ = sv.preparar("transplante_livre")
    oof = pd.read_csv(R + "oof_risco5.csv", index_col=0)
    caso, controle, w = pesos(y)
    escala = len(y) / w.sum()                            # contagens ponderadas em "pacientes equivalentes" de 418
    linhas, curvas = [], {}
    for m in ORDEM:
        r = oof[m].to_numpy()
        fpr, sens, auc = roc(r, caso, controle, w)
        curvas[m] = (fpr, sens, auc)
        for versao, pond in [("corrigida pela censura (418 equivalentes)", True), ("só desfecho conhecido", False)]:
            vp, fn, fp, vn = matriz(r, caso, controle, w, pond)
            k = escala if pond else 1
            linhas.append({"Modelo": m, "Versão": versao, "AUC ROC 5 anos": auc,
                           "VP": vp * k, "FN": fn * k, "FP": fp * k, "VN": vn * k,
                           "Sensibilidade": vp / (vp + fn), "Especificidade": vn / (vn + fp),
                           "VPP": vp / (vp + fp), "VPN": vn / (vn + fn)})
    tab = pd.DataFrame(linhas)
    tab.to_csv(R + "avaliacao_tradicional.csv", index=False)
    print(f"casos {int(caso.sum())}, controles {int(controle.sum())}, censurados antes de 5 anos {int((~caso & ~controle).sum())}")
    print(tab.round(3).to_string())

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for m, (fpr, sens, auc) in curvas.items():
        ax[0].plot(fpr, sens, color=CORES[m], lw=1.8, label=f"{m} (AUC {auc:.3f})".replace(f"{auc:.3f}", f"{auc:.3f}".replace(".", ",")))
    ax[0].plot([0, 1], [0, 1], color="grey", ls=":")
    ax[0].set_xlabel("1 − especificidade"); ax[0].set_ylabel("Sensibilidade")
    ax[0].set_title("Curva ROC em 5 anos (corrigida pela censura)", fontsize=10); ax[0].legend(fontsize=8, frameon=False)
    ref = tab[(tab.Modelo == REFERENCIA) & tab["Versão"].str.startswith("corrigida")].iloc[0]
    M = np.array([[ref.VP, ref.FN], [ref.FP, ref.VN]])
    ax[1].imshow(M, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax[1].text(j, i, f"{M[i, j]:.0f}", ha="center", va="center", fontsize=14,
                       color="white" if M[i, j] > M.max() / 2 else "black")
    ax[1].set_xticks([0, 1], ["Previsto: risco ≥ 30%", "Previsto: risco < 30%"])
    ax[1].set_yticks([0, 1], ["Evento até 5 anos", "Sem evento até 5 anos"])
    ax[1].set_title(f"Cox de Mayo, limiar de 30%: sensibilidade {ref.Sensibilidade:.0%}, especificidade {ref.Especificidade:.0%}",
                    fontsize=9)
    plt.tight_layout(); plt.savefig(R + "avaliacao_tradicional.png", dpi=150)
    print("figura gravada")


if __name__ == "__main__":
    main()
