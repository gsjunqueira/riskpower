
# RiskPower

**RiskPower** é uma ferramenta de análise de confiabilidade para sistemas elétricos de potência,
permitindo calcular indicadores como **LOLP**, **LOLE**, **EPNS**, **EENS**, **EIR**, **LOLF** e **LOLD**,
a partir da construção da **Capacity Outage Probability Table (COPT)** por enumeração exaustiva ou personalizada.

O projeto é compatível com estudos determinísticos e métodos estocásticos
como simulação de Monte Carlo e cadeias de Markov.

## Funcionalidades

- Construção da COPT por enumeração exaustiva ou personalizada.
- Cálculo de métricas clássicas de confiabilidade:
  - **LOLP** (Loss of Load Probability)
  - **LOLE** (Loss of Load Expectation)
  - **EPNS** (Expected Power Not Supplied)
  - **EENS** (Expected Energy Not Supplied)
  - **EIR** (Energy Index of Reliability)
  - **LOLF** (Loss of Load Frequency)
  - **LOLD** (Loss of Load Duration)
- Avaliação para diferentes níveis de carga e períodos.
- Integração com modelos de fluxo de potência.
- Otimização de simulações evitando execuções redundantes.

## Estrutura do Projeto

```
riskpower/
├── copt_enum.py       # Implementação principal da COPT
├── reliability.py     # Funções auxiliares para cálculo de indicadores
├── electric_models/   # Modelos elétricos e snapshots
├── reader.py          # Leitura e normalização de sistemas
└── report/            # Saída de resultados
```

## Instalação

```bash
git clone https://github.com/gsjunqueira/riskpower.git
cd riskpower
pip install -r requirements.txt
```

## Uso

```python
from copt_enum import ExhaustiveEnum
from electric_models.system import FullSystem

# Carregar sistema
fs = FullSystem(...)

# Criar COPT com até N falhas simultâneas
copt = ExhaustiveEnum(fs, incluir=("gerador", "linha", "transformador"))
copt.build_n(max_failures=2)

# Calcular indicadores
indicadores = copt.indicadores()
print(indicadores)
```

## Referências

- R. Billinton, "A reliability test system for educational purposes-basic data"
- Reliability-Constrained Economic Dispatch With Analytical Formulation of Operational Risk Evaluation

## Autor

**Giovani Santiago Junqueira**
