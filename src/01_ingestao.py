"""Etapa 1 · Ingestão.

Confere as bases brutas sem alterá-las: calcula o SHA-256 e registra tudo em
dados/bruto/MANIFEST.json. Duas conferências:
1. A base anterior (2020–2025) é idêntica à aba Base_integrada do XLSX.
2. A base nova (2000–2025) contém, sem alteração, todos os registros da base anterior.
"""
import hashlib
import json
from datetime import datetime

import numpy as np
import pandas as pd

from config import ARQ_CSV, ARQ_CSV_ANTERIOR, ARQ_XLSX, BRUTO, garantir_pastas

CHAVES = ["cod_ibge", "ano"]


def sha256(caminho):
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def comparar(a_df, b_df):
    """Retorna (chaves sem par, total de divergências de valor entre as duas tabelas)."""
    m = a_df.merge(b_df, on=CHAVES, how="outer", suffixes=("_a", "_b"), indicator=True)
    sem_par = int((m["_merge"] != "both").sum())
    divergencias = 0
    for c in [c for c in a_df.columns if c not in CHAVES]:
        x, y = m[f"{c}_a"], m[f"{c}_b"]
        if pd.api.types.is_numeric_dtype(x):
            divergencias += int((~np.isclose(x, y, equal_nan=True, rtol=1e-9, atol=1e-6)).sum())
        else:
            divergencias += int((x.fillna("") != y.fillna("")).sum())
    return sem_par, divergencias


def ler_csv(caminho):
    return pd.read_csv(caminho, dtype={"cod_ibge": str}, encoding="utf-8-sig")


def main():
    garantir_pastas()
    for arq in (ARQ_CSV, ARQ_CSV_ANTERIOR, ARQ_XLSX):
        if not arq.exists():
            raise FileNotFoundError(f"Base bruta ausente: {arq}")

    nova = ler_csv(ARQ_CSV)
    anterior = ler_csv(ARQ_CSV_ANTERIOR)
    xlsx = pd.read_excel(ARQ_XLSX, sheet_name="Base_integrada", dtype={"cod_ibge": str})

    sem_par_1, div_1 = comparar(anterior, xlsx)
    if sem_par_1 or div_1:
        raise SystemExit(f"Ingestão recusada (base anterior × XLSX): sem par={sem_par_1}, divergências={div_1}")

    # A base nova deve conter a anterior sem alterar nenhum valor
    antigos_na_nova = nova.merge(anterior[CHAVES], on=CHAVES, how="inner")
    sem_par_2, div_2 = comparar(anterior, nova[nova.set_index(CHAVES).index.isin(anterior.set_index(CHAVES).index)])
    if len(antigos_na_nova) != len(anterior) or sem_par_2 or div_2:
        raise SystemExit(f"Ingestão recusada (base nova × anterior): faltantes={len(anterior)-len(antigos_na_nova)}, "
                         f"divergências={div_2}")

    manifesto = {
        "executado_em": datetime.now().isoformat(timespec="seconds"),
        "arquivos": {
            arq.name: {"sha256": sha256(arq), "bytes": arq.stat().st_size}
            for arq in (ARQ_CSV, ARQ_CSV_ANTERIOR, ARQ_XLSX)
        },
        "base_nova": {
            "linhas": len(nova),
            "anos": [int(nova["ano"].min()), int(nova["ano"].max())],
            "receita_nominal_disponivel_desde": int(nova.loc[nova["receita_tributaria"].notna(), "ano"].min()),
            "populacao_e_ipca_desde": int(nova.loc[nova["populacao"].notna(), "ano"].min()),
            "colunas": nova.columns.tolist(),
        },
        "base_anterior": {"linhas": len(anterior), "divergencias_csv_x_xlsx": div_1},
        "registros_anteriores_preservados_na_base_nova": len(anterior),
    }
    (BRUTO / "MANIFEST.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ingestão OK: base nova com {len(nova)} linhas; {len(anterior)} registros anteriores preservados.")
    print("SHA-256 da base nova:", manifesto["arquivos"][ARQ_CSV.name]["sha256"])


if __name__ == "__main__":
    main()
