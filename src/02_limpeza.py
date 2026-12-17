"""Etapa 2 · Limpeza.

Recorta a janela do modelo (2022 a 2025), padroniza tipos e códigos IBGE e roda
os controles de qualidade. Ausências de arrecadação continuam nulas: nunca viram zero.
"""
import json

import pandas as pd

from config import (ANOS_MODELO, ARQ_CSV, AUSENTES_ESPERADOS, N_LINHAS_ESPERADAS,
                    N_MUNICIPIOS, RELATORIOS_DIR, TRATADO, garantir_pastas)


def controle(nome, esperado, obtido, critico=True, texto_esperado=None, texto_obtido=None):
    """Registra um controle. Os textos de exibição são curtos, para caber no painel."""
    return {
        "controle": nome,
        "esperado": texto_esperado if texto_esperado is not None else str(esperado),
        "obtido": texto_obtido if texto_obtido is not None else str(obtido),
        "ok": bool(esperado == obtido),
        "critico": critico,
    }


def main():
    garantir_pastas()
    df = pd.read_csv(ARQ_CSV, dtype={"cod_ibge": str}, encoding="utf-8-sig")
    df = df[df["ano"].isin(ANOS_MODELO)].copy()

    df["cod_ibge"] = df["cod_ibge"].str.strip().str.zfill(7)
    df["ano"] = df["ano"].astype(int)
    for c in ["receita_tributaria", "populacao", "receita_tributaria_real_2025",
              "ipca_medio", "fator_correcao"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["cod_ibge", "ano"]).reset_index(drop=True)

    sem_receita = df.loc[df["receita_tributaria"].isna()]
    ausentes = set(zip(sem_receita["municipio"], sem_receita["ano"].astype(int)))

    controles = [
        controle("Linhas (223 municípios × 4 exercícios)", N_LINHAS_ESPERADAS, len(df)),
        controle("Duplicatas em (cod_ibge, ano)", 0, int(df.duplicated(["cod_ibge", "ano"]).sum())),
        controle("Municípios distintos", N_MUNICIPIOS, int(df["cod_ibge"].nunique())),
        controle("Códigos IBGE com 7 caracteres", len(df), int((df["cod_ibge"].str.len() == 7).sum())),
        controle("Exercícios cobertos", ANOS_MODELO, sorted(df["ano"].unique().tolist()),
                 texto_esperado=f"{min(ANOS_MODELO)} a {max(ANOS_MODELO)}",
                 texto_obtido=f"{df['ano'].min()} a {df['ano'].max()}"),
        controle("Receitas negativas", 0, int((df["receita_tributaria"] < 0).sum())),
        controle("População não positiva", 0, int((df["populacao"] <= 0).sum())),
        controle("Ausências de arrecadação (conjunto esperado)", sorted(AUSENTES_ESPERADOS), sorted(ausentes),
                 texto_esperado=f"{len(AUSENTES_ESPERADOS)} registros",
                 texto_obtido=f"{len(ausentes)} registros, " + ("os mesmos" if ausentes == AUSENTES_ESPERADOS else "diferentes")),
    ]

    falhas = [c for c in controles if not c["ok"] and c["critico"]]
    (RELATORIOS_DIR / "controles_qualidade.json").write_text(
        json.dumps(controles, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if falhas:
        raise SystemExit(f"Controles críticos falharam: {json.dumps(falhas, ensure_ascii=False)}")

    df.to_csv(TRATADO / "base_limpa.csv", index=False, encoding="utf-8-sig")
    print(f"Limpeza OK: {len(df)} linhas, {int(df['receita_tributaria'].isna().sum())} ausências de arrecadação mantidas como nulas.")


if __name__ == "__main__":
    main()
