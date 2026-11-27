# Conjuntos de variáveis escolhidos pela importância (análise posterior, D18)

Sugestão feita na apresentação da disciplina (27/11/2026): avaliar modelos com as variáveis que mais pesaram na importância por permutação da RSF de 17 variáveis (Figura 1e), em vez das 5 de Mayo, e um Cox ampliado para as 8 variáveis da figura. Script `variaveis_selecionadas.py`; resultados em `resultados_sbcas/variaveis_*.csv`. Mesmas 25 partições, pré-processamento e busca de hiperparâmetros do estudo; referência = Cox de Mayo reestimado (C de Uno médio 0,833).

## Dois desenhos

- **(a) Conjuntos fixos da Figura 1(e).** 5 variáveis: bilirrubina, cobre urinário, albumina, estágio histológico, edema. 8 variáveis: essas 5 + ascite, protrombina e idade (= as 5 de Mayo + cobre, estágio e ascite). A importância da Figura 1(e) foi medida nas partições de teste dos mesmos 418 pacientes: escolher variáveis por ela e avaliar nesses pacientes é seleção com treino e teste (L1.3 de Kapoor e Narayanan, 2023). Resultado otimista por construção.
- **(b) Seleção dentro do treino.** Em cada partição externa, a importância por permutação da RSF de 17 variáveis é medida só no treino (3 partições internas, 3 permutações por variável, hiperparâmetros escolhidos pela busca oficial naquela partição); as k mais importantes (k = 5 e 8) alimentam um Cox e uma RSF, avaliados no teste externo.

## Resultados (C de Uno em 5 anos)

| Modelo | C médio (25 partições) | ΔC agregado | IC Bonferroni 99,4%, bootstrap | IC Bonferroni, t corrigido | Partições com ganho |
|---|---|---|---|---|---|
| (a) Cox, 5 var. da Fig. 1e | 0,849 | +0,015 | −0,007 a +0,038 | −0,015 a +0,046 | 84% |
| (a) Cox, 8 var. (Mayo + cobre, estágio, ascite) | 0,850 | +0,017 | −0,001 a +0,034 | −0,014 a +0,047 | 84% |
| (a) RSF, 5 var. da Fig. 1e | 0,841 | +0,008 | −0,022 a +0,035 | −0,030 a +0,045 | 64% |
| (a) RSF, 8 var. da Fig. 1e | 0,840 | +0,007 | −0,018 a +0,030 | −0,025 a +0,038 | 68% |
| (b) Cox, 5 var. escolhidas no treino | 0,835 | +0,006 | −0,018 a +0,029 | −0,031 a +0,035 | 52% |
| (b) Cox, 8 var. escolhidas no treino | 0,843 | +0,013 | −0,007 a +0,032 | −0,021 a +0,041 | 76% |
| (b) RSF, 5 var. escolhidas no treino | 0,827 | −0,002 | −0,032 a +0,025 | −0,044 a +0,032 | 28% |
| (b) RSF, 8 var. escolhidas no treino | 0,830 | −0,003 | −0,028 a +0,020 | −0,040 a +0,033 | 40% |

Bonferroni para as 8 comparações desta análise (nível 1 − 0,05/8). Nenhuma diferença demonstrada; nenhum ganho de 0,02 descartado.

**Estabilidade da escolha (b), vezes no top 5 das 25 partições:** bilirrubina 25, cobre 24, albumina 23, estágio 22, protrombina 13, ascite 8, edema 5, idade 3. No top 8: bilirrubina 25, albumina 25, estágio 24, cobre 24, protrombina 21, ascite 20, edema 17, idade 13. O conjunto exato das 5 da Figura 1(e) foi escolhido em só 2 das 25 partições (o edema é a posição frágil).

## Leitura

1. **Escolher variáveis olhando o teste infla o resultado.** Do desenho (a) para o (b), o ΔC cai de 0,004 a 0,010 em todos os quatro modelos; nas florestas, o ganho aparente desaparece (de +0,008 para −0,002). É outra fonte de ganho aparente, ao lado de avaliar no treino e do vazamento por `N_Days`.
2. **Cobre e estágio carregam informação além das 5 de Mayo**, e de forma estável: entram no top 5 em 24 e 22 das 25 partições, mesmo escolhidos sem ver o teste. Mas o ganho que trazem não foi demonstrado: o melhor modelo honesto, o Cox com 8 variáveis escolhidas no treino, fica em +0,013 (−0,007 a +0,032), na mesma ordem do Cox penalizado com 17 (+0,015).
3. **O ganho, se existe, vem das variáveis, não do algoritmo.** Com as mesmas variáveis escolhidas, o Cox fica à frente da RSF (0,843 contra 0,830 com 8; 0,835 contra 0,827 com 5). Isso reforça a leitura do desenho 2 × 2.
4. **Custo das variáveis extras.** O estágio exige biópsia hepática, que o modelo de Mayo evitou de propósito; o cobre urinário não é exame de rotina e falta nos 106 não randomizados (imputado neles).
5. **Trocas uma a uma (por exemplo, ascite no lugar do estágio) não foram testadas**: cada combinação a mais é outra comparação e aumenta a chance de achar diferença por acaso. O conjunto de 8 já inclui a ascite.

## Limites

Análise posterior aos resultados e sugerida após vê-los; Bonferroni só dentro desta análise; importância com 3 permutações por variável (a da Figura 1e usou 30); sem calibração, curva de decisão nem subgrupo para estes modelos.
