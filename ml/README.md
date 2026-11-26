# Módulo experimental de aprendizado de máquina

> **Status:** demonstração. Enquanto só existirem dados simulados, o modelo é
> identificado como *"demonstração com dados simulados"* e a avaliação **não é
> válida** como resultado científico. O painel funciona normalmente sem modelo.

## O que NÃO é IA neste projeto

Os estados NORMAL / ATENÇÃO / ALERTA / FALHA (no firmware e no servidor) são
**regras de limiar** configuráveis. A "regra simples" usada como comparação
(extrapolação linear da velocidade) também não é IA.

## Tarefa preditiva

Estimar, no instante `t`, se o nível **atingirá o limiar de alerta nos próximos
30 s** (horizonte experimental de bancada, `ml_horizon_s`).

- Entradas: somente leituras com `received_epoch <= t` (ver `features.py`).
- Rótulo: construído com leituras **futuras** em `(t, t+30 s]`, usadas apenas
  no `prepare_data.py`.
- Excluídos: exemplos sem observações futuras suficientes (fim do ensaio,
  interrupção de envio) e exemplos em que o nível **já está** acima do alerta
  (isso é detecção, não previsão).
- Falhas de leitura (`quality != ok`) não geram exemplos, mas permanecem no
  histórico e reduzem `valid_fraction`.
- Separação treino/teste **por ensaio completo** (`trial_id`). Nunca há leituras
  do mesmo ensaio nos dois conjuntos.

## Pipeline

```bash
# 1. dados: do banco real (data/nivel.db) ...
python ml/prepare_data.py
#    ... ou de um CSV exportado pelo painel
python ml/prepare_data.py --csv data/leituras_export.csv
#    ... ou do gerador de demonstração (SIMULADO, offline)
python ml/generate_demo_dataset.py --runs 4
python ml/prepare_data.py --csv data/demo_simulated_readings.csv

# 2. treino (salva ml/models/model.joblib e split.json)
python ml/train.py            # ou --model rf

# 3. avaliação nos ensaios de teste + comparação com a regra simples
python ml/evaluate.py         # gera ml/reports/metrics.{json,md} e confusion_matrix.png
```

Depois do treino, reinicie (ou apenas aguarde) o backend: ele carrega
`ml/models/model.joblib` automaticamente e o painel passa a mostrar a previsão
com o nome do modelo e o tipo de dado (simulado/real).

## Treinar novamente com dados reais

1. Realize **vários ensaios físicos** completos (pelo menos 4 com cruzamento do
   alerta e 4 sem), cada um criado pelo painel como ensaio REAL.
2. `python ml/prepare_data.py --source real`
3. `python ml/train.py` e `python ml/evaluate.py`.
4. Confira em `ml/reports/metrics.md` se a avaliação passou a ser válida. Os
   critérios mínimos (em `train.py`, `validity_report`) são: dados não apenas
   simulados; ≥ 4 ensaios de treino e ≥ 2 de teste; ≥ 20 positivos no treino e
   ≥ 10 no teste; ≥ 3 cenários distintos. Ajuste-os conscientemente se o
   professor definir outros.

## Arquivos

| Arquivo | Função |
|---|---|
| `features.py` | features (compartilhadas com o backend) + regra simples |
| `generate_demo_dataset.py` | leituras simuladas offline (demonstração) |
| `prepare_data.py` | janelas, rótulos, exclusões → `ml/data/dataset.csv` |
| `train.py` | separação por ensaio, treino, salvamento, critérios de validade |
| `evaluate.py` | métricas, matriz de confusão, comparação com regra simples |
| `models/` | `model.joblib`, `split.json` (gerados) |
| `reports/` | `metrics.json`, `metrics.md`, `confusion_matrix.png` (gerados) |

## Versão 1.2: levar o modelo para o ESP32 e medir a antecedência

- `python ml/export_c.py` converte o modelo `logreg` em
  `firmware/lib/Predictor/PredictorModel.h` (o ESP32 passa a prever sozinho
  depois de gravado) e gera os casos de teste
  `firmware/test/test_predictor/predictor_vectors.h`. Com a placa no USB,
  `pio test` (na pasta `firmware`) confere que o ESP32 calcula igual ao Python.
- `python ml/lead_time.py --source real --only-test` mede quantos segundos
  antes do alerta a IA e a regra de tendência avisaram, e os alarmes falsos.
- Explicação completa: `docs/09_ia_e_avisos.md`.
