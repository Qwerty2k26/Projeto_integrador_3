"""Etapa 4 · Atributos.

Cria as colunas derivadas. Cada atributo usa somente informação de exercícios
anteriores a t. Um teste de vazamento confere que o lag de t é o alvo de t−1.
"""
import numpy as np
import pandas as pd

from config import ALVO, DOCS_DIR, FEATURES, FEATURES_DIR, TRATADO, garantir_pastas


def main():
    garantir_pastas()
    df = pd.read_csv(TRATADO / "base_integrada.csv", dtype={"cod_ibge": str})
    df = df.sort_values(["cod_ibge", "ano"]).reset_index(drop=True)
    grp = df.groupby("cod_ibge", group_keys=False)

    df["receita_real_lag1"] = grp[ALVO].shift(1)
    df["receita_real_lag2"] = grp[ALVO].shift(2)
    df["populacao_lag1"] = grp["populacao"].shift(1)
    df["receita_real_per_capita_lag1"] = df["receita_real_lag1"] / df["populacao_lag1"]
    # Documentado, não usado: exige t−2
    df["variacao_receita_lag1"] = (
        (df["receita_real_lag1"] - df["receita_real_lag2"])
        / df["receita_real_lag2"].replace(0, np.nan)
    )

    # Teste de vazamento: o lag de t deve ser exatamente o alvo de t−1
    ref = df[["cod_ibge", "ano", ALVO]].copy()
    ref["ano"] = ref["ano"] + 1
    verif = df[["cod_ibge", "ano", "receita_real_lag1"]].merge(
        ref.rename(columns={ALVO: "alvo_anterior"}), on=["cod_ibge", "ano"], how="left"
    )
    assert np.allclose(verif["receita_real_lag1"], verif["alvo_anterior"], equal_nan=True), \
        "Vazamento detectado em receita_real_lag1."

    df.to_csv(FEATURES_DIR / "base_features.csv", index=False, encoding="utf-8-sig")

    ficha = pd.DataFrame([
        {"atributo": "receita_real_lag1", "formula": "receita_real(t−1), em preços de 2025",
         "fonte": "base integrada (SICONFI + IPCA)", "hipotese": "persistência da arrecadação",
         "disponibilidade": "conhecido ao final do exercício t−1", "uso": "usado no modelo",
         "risco": "ausente para alguns municípios em 2022, 2024 e 2025; sem vazamento"},
        {"atributo": "receita_real_per_capita_lag1", "formula": "receita_real(t−1) / populacao(t−1)",
         "fonte": "base integrada (SICONFI, IBGE, IPCA)", "hipotese": "normaliza o porte do município",
         "disponibilidade": "conhecido ao final de t−1", "uso": "usado no modelo",
         "risco": "população de 2023 é a do Censo 2022 repetida"},
        {"atributo": "populacao_lag1", "formula": "populacao(t−1)",
         "fonte": "IBGE (Censo 2022; estimativas 2024–2025)", "hipotese": "escala demográfica",
         "disponibilidade": "população de t−1 conhecida antes de t", "uso": "usado no modelo",
         "risco": "população de 2023 repete o Censo 2022"},
        {"atributo": "variacao_receita_lag1", "formula": "(receita_real(t−1) − receita_real(t−2)) / receita_real(t−2)",
         "fonte": "base integrada", "hipotese": "tendência recente",
         "disponibilidade": "exige t−2", "uso": "NÃO usado nesta versão",
         "risco": "indisponível para 2023 na série 2022–2025; reavaliar com mais exercícios"},
    ])
    ficha.to_csv(DOCS_DIR / "fichas" / "ficha_atributos.csv", index=False, encoding="utf-8-sig")

    print(f"Atributos OK: {len(df)} linhas. Teste de vazamento de lag passou.")
    print("Atributos do modelo:", FEATURES)


if __name__ == "__main__":
    main()
