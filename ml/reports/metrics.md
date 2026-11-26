# Avaliação do modelo experimental

- Modelo: **logreg (alerta em 30 s)** — demonstração com dados simulados
- Treinado em: 2026-11-15T20:17:25+00:00
- Ensaios de treino: 20 · ensaios de teste: 8
- Exemplos de teste: 173 (positivos: 5)

| Métrica | Modelo ML | Regra simples |
|---|---|---|
| accuracy | 0.9827 | 0.9884 |
| precision | 0.625 | 0.7143 |
| recall | 1.0 | 1.0 |
| f1 | 0.7692 | 0.8333 |
| roc_auc | 1.0 | — |

Matriz de confusão (modelo): TN=165 FP=3 FN=0 TP=5
Matriz de confusão (regra):  TN=166 FP=2 FN=0 TP=5

**A AVALIAÇÃO AINDA NÃO É VÁLIDA** pelos critérios do projeto:
- apenas dados simulados: modelo é demonstração, não validação
- poucos exemplos positivos (treino=16, teste=5)
