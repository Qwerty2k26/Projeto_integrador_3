# PI3 - Coleta e integração da base de arrecadação tributária municipal (PB)

Coleta de receitas tributárias (SICONFI/Tesouro Nacional, DCA Anexo I-C), população (IBGE SIDRA) e IPCA (IBGE SIDRA) para os 223 municípios paraibanos.

Período de coleta de receitas: **2000 a 2026**. Grade final da base integrada: **2022 a 2025**.

```
# Pacotes necessários
import time
import requests
import pandas as pd
from IPython.display import display

URL_BASE = 'https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt'
URL_DCA = f'{URL_BASE}/dca'
ANOS_COLETA = list(range(2000, 2027))   # coleta de receitas: 2000 a 2026
ANOS_BASE = list(range(2020, 2026))     # grade final da base: 2022 a 2025
PAUSA = 1                               # segundos entre requisições
COD_RECEITA_TRIBUTARIA = 'RO1.1.0.0.00.0.0'  # Impostos, Taxas e Contribuições de Melhoria
```

## 1. Lista de municípios da Paraíba (SICONFI)

```
resposta = requests.get(f'{URL_BASE}/entes', timeout=60)
resposta.raise_for_status()

entes = pd.DataFrame(resposta.json()['items'])
print('Registros:', len(entes))
print('Colunas:', entes.columns.tolist())

# Filtrar municípios (esfera 'M') da Paraíba
pb = entes[(entes['uf'] == 'PB') & (entes['esfera'] == 'M')].copy()

# Padronizar código IBGE para 7 dígitos (remove sufixo '.0' lido como float)
pb['cod_ibge'] = pb['cod_ibge'].astype(str).str.split('.').str[0].str.zfill(7)

# Um registro por município: o exercício mais recente
municipios_pb = (
    pb.sort_values('exercicio')
      .drop_duplicates(subset='cod_ibge', keep='last')
      .sort_values('ente')
      .reset_index(drop=True)
)

print('Registros PB:', len(pb))
print('Municípios distintos:', municipios_pb['cod_ibge'].nunique())
display(municipios_pb[['cod_ibge', 'ente', 'uf', 'exercicio', 'populacao']].head())
```

## 2. Teste de estrutura da API DCA (um município, um ano)

```
parametros = {'an_exercicio': 2025, 'id_ente': 2500205, 'no_anexo': 'DCA-Anexo I-C'}

resposta = requests.get(URL_DCA, params=parametros, timeout=60)
print('Status HTTP:', resposta.status_code)
resposta.raise_for_status()

resultado = resposta.json()
print('Quantidade de registros:', resultado.get('count'))
print('Existem mais páginas?', resultado.get('hasMore'))

dca_teste = pd.DataFrame(resultado.get('items', []))
print('Colunas:', dca_teste.columns.tolist())
display(dca_teste.head(10))
```

```
# Conferir a linha de receita tributária realizada
receita_teste = dca_teste[
    (dca_teste['coluna'] == 'Receitas Brutas Realizadas') &
    (dca_teste['cod_conta'] == COD_RECEITA_TRIBUTARIA)
]
display(receita_teste[['exercicio', 'instituicao', 'conta', 'valor']])
```

## 3. Coleta de receitas tributárias (2000 a 2026)

Atenção: 223 municípios × 27 anos = 6.021 requisições. Com pausa de 1 segundo, a execução leva **pelo menos cerca de 1h40**, sem contar o tempo de resposta do servidor.

```
def buscar_receita_municipal(cod_ibge, ano):
    """Retorna a receita tributária realizada de um município em um ano, ou None."""
    parametros = {
        'an_exercicio': ano,
        'id_ente': int(cod_ibge),
        'no_anexo': 'DCA-Anexo I-C'
    }
    resposta = requests.get(URL_DCA, params=parametros, timeout=60)
    resposta.raise_for_status()

    df = pd.DataFrame(resposta.json().get('items', []))
    if df.empty:
        return None

    receita = df[
        (df['coluna'] == 'Receitas Brutas Realizadas') &
        (df['cod_conta'] == COD_RECEITA_TRIBUTARIA)
    ]
    if receita.empty:
        return None

    return {
        'cod_ibge': str(cod_ibge).zfill(7),
        'ano': ano,
        'receita_tributaria': receita['valor'].iloc[0]
    }

# Teste rápido
print(buscar_receita_municipal(2500205, 2025))
```

```
resultados = []
falhas = []

for _, municipio in municipios_pb.iterrows():
    cod_ibge = municipio['cod_ibge']
    nome = municipio['ente']

    for ano in ANOS_COLETA:
        try:
            resultado = buscar_receita_municipal(cod_ibge, ano)
            if resultado is not None:
                resultado['municipio'] = nome
                resultados.append(resultado)
            else:
                falhas.append({'cod_ibge': cod_ibge, 'municipio': nome,
                               'ano': ano, 'motivo': 'Receita não encontrada'})
        except Exception as erro:
            falhas.append({'cod_ibge': cod_ibge, 'municipio': nome,
                           'ano': ano, 'motivo': str(erro)})

        time.sleep(PAUSA)

df_receitas = pd.DataFrame(resultados)
df_falhas = pd.DataFrame(falhas)

print('Registros coletados:', len(df_receitas))
print('Falhas ou ausências:', len(df_falhas))
print('Municípios com dados:', df_receitas['cod_ibge'].nunique())
display(df_receitas.head())
display(df_falhas.head())
```

## 4. Diagnóstico das falhas

Para cada falha, verifica se a API devolveu algum registro e se existe conta de impostos/taxas no anexo. Uma conta encontrada não garante que o valor esteja correto.

```
diagnostico = []

for _, falha in df_falhas.iterrows():
    try:
        parametros = {
            'an_exercicio': int(falha['ano']),
            'id_ente': int(falha['cod_ibge']),
            'no_anexo': 'DCA-Anexo I-C'
        }
        resposta = requests.get(URL_DCA, params=parametros, timeout=60)
        resposta.raise_for_status()
        df = pd.DataFrame(resposta.json().get('items', []))

        if df.empty:
            situacao = 'Nenhum registro retornado'
        else:
            suspeitas = df[df['conta'].str.contains(
                'Impostos|Taxas|Contribuições de Melhoria',
                case=False, na=False)]
            situacao = 'Conta não localizada' if suspeitas.empty else 'Conta encontrada para inspeção'
    except Exception as erro:
        situacao = f'Erro: {erro}'

    diagnostico.append({'municipio': falha['municipio'], 'ano': falha['ano'], 'situacao': situacao})
    time.sleep(PAUSA)

df_diagnostico = pd.DataFrame(diagnostico)
display(df_diagnostico['situacao'].value_counts())
display(df_diagnostico.head(20))
```

## 5. Grade completa município × ano (2022 a 2025)

Garante uma linha por município e ano, mesmo quando a receita não foi encontrada (valor nulo).

```
grade = pd.MultiIndex.from_product(
    [municipios_pb['cod_ibge'], ANOS_BASE],
    names=['cod_ibge', 'ano']
).to_frame(index=False)

df_base = grade.merge(
    df_receitas[['cod_ibge', 'ano', 'receita_tributaria']],
    on=['cod_ibge', 'ano'],
    how='left'
)

df_base = df_base.merge(
    municipios_pb[['cod_ibge', 'ente']].rename(columns={'ente': 'municipio'}),
    on='cod_ibge',
    how='left'
)

print('Total de observações:', len(df_base))
print('Receitas ausentes:', df_base['receita_tributaria'].isna().sum())
print('Municípios:', df_base['cod_ibge'].nunique())
display(df_base.head(10))
```

## 6. Controle de qualidade da receita

```
print('Duplicados na chave município-ano:', df_base.duplicated(subset=['cod_ibge', 'ano']).sum())
print('Receitas negativas:', (df_base['receita_tributaria'] < 0).sum())

print('\nAusências por exercício:')
display(df_base.groupby('ano')['receita_tributaria'].apply(lambda x: x.isna().sum()))

print('Estatísticas descritivas:')
display(df_base['receita_tributaria'].describe())
```

```
# Maiores receitas, para detectar outliers ou erros de escala
display(
    df_base.dropna(subset=['receita_tributaria'])
           .sort_values('receita_tributaria', ascending=False)
           [['municipio', 'ano', 'receita_tributaria']]
           .head(15)
)
```

## 7. População (IBGE SIDRA)

- **2022:** Censo Demográfico 2022 (tabela 4709).
- **2023:** cópia da população do Censo 2022, como referência (sem estimativa publicada para esse ano na tabela 6579).
- **2024 em diante:** estimativa anual (tabela 6579). Anos sem publicação são ignorados.

Cada ano recebe uma única fonte, para não duplicar a chave município-ano.

```
def ler_sidra(url):
    """Lê uma tabela do SIDRA, removendo a linha de cabeçalho, e padroniza as colunas."""
    resposta = requests.get(url, timeout=(20, 90))
    resposta.raise_for_status()
    dados = resposta.json()
    if len(dados) <= 1:
        return pd.DataFrame(columns=['cod_ibge', 'municipio', 'ano', 'populacao'])
    df = pd.DataFrame(dados).iloc[1:][['D1C', 'D1N', 'D3N', 'V']].copy()
    df.columns = ['cod_ibge', 'municipio', 'ano', 'populacao']
    df['cod_ibge'] = df['cod_ibge'].astype(str).str.zfill(7)
    df['ano'] = df['ano'].astype(int)
    df['populacao'] = pd.to_numeric(df['populacao'], errors='coerce')
    return df

# Estimativas anuais (tabela 6579) para 2024 em diante
lista_estimativas = []
for ano in [2024, 2025, 2026]:
    url = f'https://apisidra.ibge.gov.br/values/t/6579/n6/in n3 25/v/9324/p/{ano}'
    try:
        df_ano = ler_sidra(url)
        df_ano['fonte_populacao'] = 'Estimativa IBGE - Tabela 6579'
        lista_estimativas.append(df_ano)
        print(f'{ano}: {len(df_ano)} registros')
    except Exception as erro:
        print(f'{ano}: não disponível ({erro})')
    time.sleep(PAUSA)

df_estimativas = pd.concat(lista_estimativas, ignore_index=True) if lista_estimativas else pd.DataFrame()
print('Anos de estimativa obtidos:', sorted(df_estimativas['ano'].unique()) if not df_estimativas.empty else 'nenhum')
```

```
# Censo Demográfico 2022 (tabela 4709)
df_censo = ler_sidra('https://apisidra.ibge.gov.br/values/t/4709/n6/in n3 25/v/93/p/2022')
df_censo['fonte_populacao'] = 'Censo Demográfico 2022'

print('Censo 2022 - registros:', len(df_censo), '| municípios:', df_censo['cod_ibge'].nunique())
display(df_censo.head())
```

```
# 2023: cópia do Censo 2022, marcada como referência
df_pop_2023 = df_censo.copy()
df_pop_2023['ano'] = 2023
df_pop_2023['fonte_populacao'] = 'Censo Demográfico 2022 - referência para 2023'

# Montar a população: Censo 2022, referência 2023 e estimativas 2024+
partes = [df_censo, df_pop_2023]
if not df_estimativas.empty:
    partes.append(df_estimativas[df_estimativas['ano'] >= 2024])

df_populacao_completa = (
    pd.concat(partes, ignore_index=True)
      .sort_values(['cod_ibge', 'ano'])
      .reset_index(drop=True)
)

duplicados_pop = df_populacao_completa.duplicated(subset=['cod_ibge', 'ano']).sum()
print('Duplicados município-ano na população:', duplicados_pop)
assert duplicados_pop == 0, 'População com duplicatas: revisar as fontes por ano.'

print('Registros por ano:')
display(df_populacao_completa.groupby('ano').size())
```

```
# Conciliação de códigos entre receitas e população
codigos_receita = set(df_base['cod_ibge'])
codigos_populacao = set(df_populacao_completa['cod_ibge'])

print('Códigos na base de receitas:', len(codigos_receita))
print('Códigos na base populacional:', len(codigos_populacao))
print('Exclusivos das receitas:', len(codigos_receita - codigos_populacao))
print('Exclusivos da população:', len(codigos_populacao - codigos_receita))
```

```
# Junção da população com a base de receitas
df_base_pop = df_base.merge(
    df_populacao_completa[['cod_ibge', 'ano', 'populacao', 'fonte_populacao']],
    on=['cod_ibge', 'ano'],
    how='left',
    validate='one_to_one'
)

print('Dimensão:', df_base_pop.shape)
print('Valores ausentes:')
print(df_base_pop.isna().sum())
display(df_base_pop.head(10))
```

## 8. IPCA e correção monetária (base: 2025)

Tabela 1737 (IPCA), variável 2266 (número-índice). Calcula a média anual do índice mensal e o fator de correção `IPCA_2025 / IPCA_ano`, para expressar todas as receitas em valores de 2025.

```
URL_IPCA = 'https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/2266/p/202201-202512'

resposta = requests.get(URL_IPCA, timeout=60)
resposta.raise_for_status()

# A primeira linha é cabeçalho
df_ipca = pd.DataFrame(resposta.json()[1:])[['D3C', 'V']].rename(columns={'D3C': 'mes_codigo', 'V': 'numero_indice'})
df_ipca['ano'] = df_ipca['mes_codigo'].astype(str).str[:4].astype(int)
df_ipca['numero_indice'] = pd.to_numeric(df_ipca['numero_indice'], errors='coerce')

df_ipca_anual = (
    df_ipca.groupby('ano')
           .agg(ipca_medio=('numero_indice', 'mean'),
                meses_disponiveis=('numero_indice', 'count'))
           .reset_index()
)

ipca_base = df_ipca_anual.loc[df_ipca_anual['ano'] == 2025, 'ipca_medio'].iloc[0]
df_ipca_anual['fator_correcao'] = ipca_base / df_ipca_anual['ipca_medio']

print('Dados mensais:', df_ipca.shape)
display(df_ipca_anual)
```

```
df_base_integrada = df_base_pop.merge(
    df_ipca_anual[['ano', 'ipca_medio', 'fator_correcao']],
    on='ano',
    how='left',
    validate='many_to_one'
)

df_base_integrada['receita_tributaria_real_2025'] = (
    df_base_integrada['receita_tributaria'] * df_base_integrada['fator_correcao']
)

# Organizar colunas
df_base_integrada = df_base_integrada[[
    'cod_ibge', 'municipio', 'ano', 'receita_tributaria', 'populacao',
    'fonte_populacao', 'ipca_medio', 'fator_correcao', 'receita_tributaria_real_2025'
]]

print('Dimensão final:', df_base_integrada.shape)
print('Valores ausentes:')
print(df_base_integrada.isna().sum())
```

## 9. Verificações de integridade

```
print('Duplicados município-ano:', df_base_integrada.duplicated(subset=['cod_ibge', 'ano']).sum())
print('Populações inválidas (<= 0 ou nulas):', (df_base_integrada['populacao'] <= 0).sum() + df_base_integrada['populacao'].isna().sum())
print('Receitas negativas:', (df_base_integrada['receita_tributaria'] < 0).sum())
print('Fatores de correção ausentes:', df_base_integrada['fator_correcao'].isna().sum())

# Em 2025 a receita real deve ser igual à nominal
df_2025 = df_base_integrada[df_base_integrada['ano'] == 2025]
diferenca_2025 = (df_2025['receita_tributaria'] - df_2025['receita_tributaria_real_2025']).abs().max()
print('Diferença máxima nominal x real em 2025:', diferenca_2025)

display(
    df_base_integrada.groupby('ano').agg(
        registros=('cod_ibge', 'size'),
        receitas_disponiveis=('receita_tributaria', 'count'),
        populacao_disponivel=('populacao', 'count')
    )
)
```

## 10. Exportação

```
df_receitas_ausentes = df_base_integrada[df_base_integrada['receita_tributaria'].isna()].copy()

df_base_integrada.to_csv('base_integrada_PI3Atualizada.csv', index=False, encoding='utf-8-sig')

with pd.ExcelWriter('base_integrada_PI3ATualizada.xlsx', engine='openpyxl') as writer:
    df_base_integrada.to_excel(writer, sheet_name='Base_integrada', index=False)
    df_receitas_ausentes.to_excel(writer, sheet_name='Receitas_ausentes', index=False)
    df_ipca_anual.to_excel(writer, sheet_name='IPCA_anual', index=False)
    df_diagnostico.to_excel(writer, sheet_name='Diagnostico_falhas', index=False)

print('Arquivos exportados: base_integrada_PI3.csv e base_integrada_PI3.xlsx')
```