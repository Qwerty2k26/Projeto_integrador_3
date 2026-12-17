"""Etapa 3 · Integração.

Junta o IPCA anual (segunda fonte, aba IPCA_anual do XLSX) à base limpa pela chave 'ano',
com validate='many_to_one'. Confere a contagem de linhas antes e depois e recalcula
o fator de correção e a receita real para verificar a integração.
"""
import numpy as np
import pandas as pd

from config import ARQ_XLSX, TRATADO, ALVO, garantir_pastas


def main():
    garantir_pastas()
    base = pd.read_csv(TRATADO / "base_limpa.csv", dtype={"cod_ibge": str})
    ipca = pd.read_excel(ARQ_XLSX, sheet_name="IPCA_anual")

    antes = len(base)
    integrada = base.merge(
        ipca[["ano", "ipca_medio", "fator_correcao"]],
        on="ano", how="left", suffixes=("", "_ipca"), validate="many_to_one",
    )
    assert len(integrada) == antes, "A integração mudou a contagem de linhas."

    # Conferência: o fator armazenado e a receita real precisam bater com o recálculo
    dif_fator = (integrada["fator_correcao"] - integrada["fator_correcao_ipca"]).abs().max()
    dif_real = (integrada["receita_tributaria"] * integrada["fator_correcao_ipca"]
                - integrada[ALVO]).abs().max()
    nominal_real_2025 = (integrada.loc[integrada["ano"] == 2025, "receita_tributaria"]
                         - integrada.loc[integrada["ano"] == 2025, ALVO]).abs().max()
    for nome, valor in [("fator de correção", dif_fator), ("receita real", dif_real),
                        ("nominal × real em 2025", nominal_real_2025)]:
        assert np.isnan(valor) or valor < 1e-6, f"Falha na conferência: {nome} ({valor})"

    integrada = integrada.drop(columns=["ipca_medio_ipca", "fator_correcao_ipca"])
    integrada.to_csv(TRATADO / "base_integrada.csv", index=False, encoding="utf-8-sig")
    print(f"Integração OK: {len(integrada)} linhas. Fator de correção e receita real conferidos.")


if __name__ == "__main__":
    main()
