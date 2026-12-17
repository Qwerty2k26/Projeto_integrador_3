"""Etapa 8 · Incerteza e exploração (complementar; não muda o modelo oficial).

1. Intervalo de confiança bootstrap (5.000 reamostras de municípios) para o MAE do
   modelo, da persistência e da média, e para a diferença de MAE modelo − persistência.
2. Teste de Diebold-Mariano (perda absoluta) do modelo contra a persistência, no teste.
3. Exploração em VALIDAÇÃO (2024) de duas variantes: alvo em logaritmo e alvo per capita.
   Não são usadas no teste. Se alguma ganhar na validação, trocar o modelo oficial exige
   reavaliar o teste com --forcar e justificativa documentada.
"""
import json
from math import erf, sqrt

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from config import ALVO, FEATURES, N_BOOTSTRAP, RELATORIOS_DIR, SEMENTE, SPLIT_DIR, garantir_pastas


def ler(nome):
    return pd.read_csv(SPLIT_DIR / f"{nome}.csv", dtype={"cod_ibge": str})


def mae(e):
    return float(np.mean(np.abs(e)))


def ic_bootstrap(valores_fn, n, rng):
    """valores_fn(idx) -> estatística; retorna (estimativa, IC 95%)."""
    est = valores_fn(np.arange(n))
    reamostras = np.array([valores_fn(rng.integers(0, n, n)) for _ in range(N_BOOTSTRAP)])
    return float(est), [float(np.percentile(reamostras, 2.5)), float(np.percentile(reamostras, 97.5))]


def diebold_mariano(e_mod, e_ref):
    d = np.abs(e_mod) - np.abs(e_ref)
    n = len(d)
    estat = d.mean() / np.sqrt(d.var(ddof=1) / n)
    p = 2 * (1 - 0.5 * (1 + erf(abs(estat) / sqrt(2))))
    return float(estat), float(p)


def variantes_validacao(tr, va):
    """Modelos alternativos, ajustados só no treino (2023) e avaliados na validação (2024)."""
    saidas = {}
    y_tr, y_va = tr[ALVO].values, va[ALVO].values

    # Linear oficial, para referência
    lin = make_pipeline(StandardScaler(), LinearRegression()).fit(tr[FEATURES], y_tr)
    saidas["Regressão linear (oficial)"] = mae(y_va - lin.predict(va[FEATURES]))

    # Alvo em logaritmo, com correção de retransformação (smearing de Duan)
    X_tr = np.log(tr[FEATURES].values.astype(float).clip(min=1))
    X_va = np.log(va[FEATURES].values.astype(float).clip(min=1))
    log_lin = LinearRegression().fit(X_tr, np.log(y_tr))
    fator = np.mean(np.exp(np.log(y_tr) - log_lin.predict(X_tr)))
    saidas["Log-linear (alvo em logaritmo)"] = mae(y_va - np.exp(log_lin.predict(X_va)) * fator)

    # Alvo per capita: receita por habitante de t, multiplicada pela população de t−1
    pop_tr, pop_va = tr["populacao_lag1"].values, va["populacao_lag1"].values
    pc_lin = make_pipeline(StandardScaler(), LinearRegression()).fit(
        tr[["receita_real_per_capita_lag1", "populacao_lag1"]], y_tr / pop_tr)
    prev_pc = pc_lin.predict(va[["receita_real_per_capita_lag1", "populacao_lag1"]]) * pop_va
    saidas["Per capita (alvo dividido pela população)"] = mae(y_va - prev_pc)
    return saidas


def main():
    garantir_pastas()
    rng = np.random.default_rng(SEMENTE)

    previsoes = pd.read_csv(RELATORIOS_DIR / "previsoes_teste.csv", dtype={"cod_ibge": str})
    e_mod = (previsoes[ALVO] - previsoes["previsao"]).values
    e_pers = (previsoes[ALVO] - previsoes["receita_real_lag1"]).values
    y = previsoes[ALVO].values
    media_treino = ler("final_treino")[ALVO].mean()
    e_media = y - media_treino
    n = len(y)

    mae_mod, ic_mod = ic_bootstrap(lambda i: mae(e_mod[i]), n, rng)
    mae_pers, ic_pers = ic_bootstrap(lambda i: mae(e_pers[i]), n, rng)
    mae_med, ic_med = ic_bootstrap(lambda i: mae(e_media[i]), n, rng)
    dif_est = mae_mod - mae_pers
    dif_ic = ic_bootstrap(lambda i: mae(e_mod[i]) - mae(e_pers[i]), n, rng)[1]
    dm, p = diebold_mariano(e_mod, e_pers)

    mdape = lambda e, yy: float(np.median(np.abs(e) / yy) * 100)
    resultado = {
        "teste_2025": {
            "n": n,
            "MAE_modelo": {"valor": mae_mod, "IC95_bootstrap": ic_mod},
            "MAE_persistencia": {"valor": mae_pers, "IC95_bootstrap": ic_pers},
            "MAE_media_treino": {"valor": mae_med, "IC95_bootstrap": ic_med},
            "diferenca_MAE_modelo_menos_persistencia": {"valor": dif_est, "IC95_bootstrap": dif_ic,
                                                         "leitura": "IC abaixo de zero indica que o modelo erra menos que a persistência"},
            "diebold_mariano_perda_absoluta": {"estatistica": dm, "p_valor_bicaudal": p,
                                               "leitura": "p < 0,05 indica diferença de erro não explicada pelo acaso"},
            "MAE_medio_da_receita_pct": float(mae_mod / y.mean() * 100),
            "mediana_erro_percentual_modelo": mdape(e_mod, y),
            "mediana_erro_percentual_persistencia": mdape(e_pers, y),
            "receita_media_2025": float(y.mean()),
            "receita_mediana_2025": float(np.median(y)),
        },
        "validacao_exploratoria_2024": {
            "observacao": "Calculado só no treino 2023 e na validação 2024. Não substitui o modelo oficial.",
            "MAE": {},
        },
        "bootstrap_reamostras": N_BOOTSTRAP,
    }

    tr = ler("desenvolvimento_treino")
    va = ler("desenvolvimento_validacao")
    exp = variantes_validacao(tr, va)
    resultado["validacao_exploratoria_2024"]["MAE"] = {k: float(v) for k, v in exp.items()}
    pd.DataFrame([{"variante": k, "MAE_validacao": v} for k, v in exp.items()]).sort_values("MAE_validacao").to_csv(
        RELATORIOS_DIR / "exploratorio_validacao.csv", index=False, encoding="utf-8-sig")

    (RELATORIOS_DIR / "incerteza.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    t = resultado["teste_2025"]
    print(f"MAE modelo {mae_mod:,.0f} IC95 [{ic_mod[0]:,.0f}; {ic_mod[1]:,.0f}]")
    print(f"Diferença vs persistência {dif_est:,.0f} IC95 [{dif_ic[0]:,.0f}; {dif_ic[1]:,.0f}] · DM p={p:.4f}")
    print("Validação exploratória:", {k: round(v) for k, v in resultado["validacao_exploratoria_2024"]["MAE"].items()})


if __name__ == "__main__":
    main()
