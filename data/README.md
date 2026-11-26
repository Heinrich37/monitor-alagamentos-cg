# Pasta de dados

| Arquivo | Conteúdo |
|---|---|
| `nivel.db` | banco SQLite criado pelo backend (não versionar; apague para zerar) |
| `planilha_testes_fisicos.csv` | **em branco** – preencher durante os ensaios físicos |
| `planilha_calibracao.csv` | **em branco** – preencher na calibração com régua |
| `demo_simulated_readings.csv` | leituras **SIMULADAS** geradas por `ml/generate_demo_dataset.py` (demonstração do pipeline de ML; não são medições) |
| `resultados/` | gráficos e métricas gerados por `tests/analisar_resultados_fisicos.py` |
| `*.csv` exportados pelo painel | salve aqui com o nome do ensaio (ex.: `E03_subida_lenta.csv`) |

Nenhum arquivo desta pasta contém medições físicas reais até que você as colete.
