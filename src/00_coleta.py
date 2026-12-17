"""Etapa 0 · Coleta (opcional).

Consulta as APIs públicas e monta uma base de 2000 a 2026 em dados/coleta/.
Não é executada por padrão (run_pipeline.py não a chama) e NÃO alimenta o modelo atual:
o modelo usa a base bruta 2020–2025 de dados/bruto/. Esta etapa serve para reproduzir
a coleta a partir da fonte e para estender a série no futuro.

Fontes: SICONFI/Tesouro (DCA Anexo I-C), IBGE SIDRA (tabelas 6579, 4709 e 1737).

Atenção: requer acesso à internet e às APIs. O progresso é salvo em checkpoint:
se a execução for interrompida, rodar de novo retoma de onde parou.
Duração estimada: pelo menos 1h40 (6.021 consultas com pausa de 1 s).
"""
import time

import pandas as pd
import requests

from config import RAIZ, garantir_pastas

PASTA = RAIZ / "dados" / "coleta"
ARQ_CHECKPOINT = PASTA / "coleta_receitas_bruta.csv"
ARQ_SAIDA = PASTA / "base_integrada_2000_2026.csv"

URL_BASE = "https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt"
URL_DCA = f"{URL_BASE}/dca"
ANOS = list(range(2000, 2027))
PAUSA = 1
COD_RECEITA_TRIBUTARIA = "RO1.1.0.0.00.0.0"  # Impostos, Taxas e Contribuições de Melhoria
PADRAO_CONTA_IMPOSTOS = "Impostos|Taxas|Contribuições de Melhoria"


def lista_municipios():
    resposta = requests.get(f"{URL_BASE}/entes", timeout=60)
    resposta.raise_for_status()
    entes = pd.DataFrame(resposta.json()["items"])
    pb = entes[(entes["uf"] == "PB") & (entes["esfera"] == "M")].copy()
    pb["cod_ibge"] = pb["cod_ibge"].astype(str).str.split(".").str[0].str.zfill(7)
    return (pb.sort_values("exercicio")
              .drop_duplicates(subset="cod_ibge", keep="last")
              .sort_values("ente")
              .reset_index(drop=True))


def consultar_dca(cod_ibge, ano):
    """Uma requisição por município e ano. Retorna status e valor."""
    resposta = requests.get(URL_DCA, params={"an_exercicio": ano, "id_ente": int(cod_ibge),
                                             "no_anexo": "DCA-Anexo I-C"}, timeout=60)
    resposta.raise_for_status()
    df = pd.DataFrame(resposta.json().get("items", []))
    registro = {"cod_ibge": str(cod_ibge).zfill(7), "ano": ano, "n_itens": len(df),
                "status": None, "receita_tributaria": None, "contas_candidatas": None}
    if df.empty:
        registro["status"] = "sem_registro_na_api"
        return registro

    realizada = df[df["coluna"] == "Receitas Brutas Realizadas"]
    receita = realizada[realizada["cod_conta"] == COD_RECEITA_TRIBUTARIA]
    if not receita.empty:
        registro["status"] = "ok"
        registro["receita_tributaria"] = receita["valor"].iloc[0]
        return registro

    candidatas = realizada[realizada["conta"].str.contains(PADRAO_CONTA_IMPOSTOS, case=False, na=False)]
    if not candidatas.empty:
        registro["contas_candidatas"] = "; ".join(
            f"{cod}={nome}" for cod, nome in zip(candidatas["cod_conta"], candidatas["conta"]))
    registro["status"] = "conta_nao_padrao" if not candidatas.empty else "conta_nao_localizada"
    return registro


def coletar_receitas(municipios):
    registros = []
    if ARQ_CHECKPOINT.exists():
        anterior = pd.read_csv(ARQ_CHECKPOINT, dtype={"cod_ibge": str})
        registros = [r for r in anterior.to_dict("records") if r["status"] != "erro_requisicao"]
        print("Retomando com", len(registros), "consultas já salvas")
    feitos = {(r["cod_ibge"], int(r["ano"])) for r in registros}

    pendentes = [(m.cod_ibge, m.ente, ano) for m in municipios.itertuples()
                 for ano in ANOS if (m.cod_ibge, ano) not in feitos]
    print("Consultas pendentes:", len(pendentes))

    for i, (cod, nome, ano) in enumerate(pendentes, 1):
        try:
            reg = consultar_dca(cod, ano)
        except Exception as erro:
            reg = {"cod_ibge": cod, "ano": ano, "n_itens": None, "status": "erro_requisicao",
                   "receita_tributaria": None, "contas_candidatas": str(erro)[:300]}
        reg["municipio"] = nome
        registros.append(reg)
        if i % 200 == 0 or i == len(pendentes):
            pd.DataFrame(registros).to_csv(ARQ_CHECKPOINT, index=False)
            print(f"{i}/{len(pendentes)} consultas")
        time.sleep(PAUSA)

    coleta = pd.DataFrame(registros)
    coleta.to_csv(ARQ_CHECKPOINT, index=False)
    return coleta


def ler_sidra(url):
    resposta = requests.get(url, timeout=(20, 90))
    resposta.raise_for_status()
    dados = resposta.json()
    if len(dados) <= 1:
        return pd.DataFrame(columns=["cod_ibge", "ano", "populacao"])
    df = pd.DataFrame(dados).iloc[1:][["D1C", "D3N", "V"]].copy()
    df.columns = ["cod_ibge", "ano", "populacao"]
    df["cod_ibge"] = df["cod_ibge"].astype(str).str.zfill(7)
    df["ano"] = df["ano"].astype(int)
    df["populacao"] = pd.to_numeric(df["populacao"], errors="coerce")
    return df


def coletar_populacao():
    partes = []
    for ano in [a for a in ANOS if a not in (2022, 2023)]:
        try:
            df = ler_sidra(f"https://apisidra.ibge.gov.br/values/t/6579/n6/in n3 25/v/9324/p/{ano}")
            if not df.empty:
                partes.append(df)
        except Exception as erro:
            print(f"população {ano}: indisponível ({erro})")
        time.sleep(PAUSA)
    censo = ler_sidra("https://apisidra.ibge.gov.br/values/t/4709/n6/in n3 25/v/93/p/2022")
    censo2023 = censo.assign(ano=2023)
    return pd.concat([*partes, censo, censo2023], ignore_index=True)


def coletar_ipca():
    resposta = requests.get("https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/2266/p/200001-202612",
                            timeout=120)
    resposta.raise_for_status()
    df = pd.DataFrame(resposta.json()[1:])[["D3C", "V"]].rename(columns={"D3C": "mes", "V": "indice"})
    df["ano"] = df["mes"].astype(str).str[:4].astype(int)
    df["indice"] = pd.to_numeric(df["indice"], errors="coerce")
    anual = df.dropna(subset=["indice"]).groupby("ano").agg(
        ipca_medio=("indice", "mean"), meses_disponiveis=("indice", "count")).reset_index()
    base = anual.loc[anual["ano"] == 2025, "ipca_medio"].iloc[0]
    anual["fator_correcao"] = base / anual["ipca_medio"]
    return anual


def main():
    garantir_pastas()
    PASTA.mkdir(parents=True, exist_ok=True)
    municipios = lista_municipios()
    print("Municípios:", len(municipios))

    coleta = coletar_receitas(municipios)
    receitas = coleta[coleta["status"] == "ok"][["cod_ibge", "ano", "receita_tributaria"]].copy()
    receitas["receita_tributaria"] = pd.to_numeric(receitas["receita_tributaria"], errors="coerce")

    grade = pd.MultiIndex.from_product([municipios["cod_ibge"], ANOS],
                                       names=["cod_ibge", "ano"]).to_frame(index=False)
    base = grade.merge(receitas, on=["cod_ibge", "ano"], how="left", validate="one_to_one")
    base = base.merge(municipios[["cod_ibge", "ente"]].rename(columns={"ente": "municipio"}),
                      on="cod_ibge", how="left")

    populacao = coletar_populacao()
    base = base.merge(populacao, on=["cod_ibge", "ano"], how="left", validate="one_to_one")

    base = base.merge(coletar_ipca(), on="ano", how="left", validate="many_to_one")
    base["receita_real_2025"] = base["receita_tributaria"] * base["fator_correcao"]

    assert len(base) == len(municipios) * len(ANOS), "Grade incompleta."
    base.to_csv(ARQ_SAIDA, index=False, encoding="utf-8-sig")
    print(f"Base salva em {ARQ_SAIDA}: {len(base)} linhas.")


if __name__ == "__main__":
    main()
