# Antecedência do aviso

- Origem dos dados: **simulated**
- Modelo: logreg (alerta em 30 s) · demonstração com dados simulados
- Ensaios: 8 (1 subiram até o alerta; 0 já começaram no alerta e ficaram de fora)
- Ensaios usados: só os de TESTE (não vistos no treino)

Referência: o alarme comum por limiar avisa só quando o nível chega ao alerta (0 s).

| Método | Avisou antes | Antecedência média | Mediana | Mínima | Alarmes falsos |
|---|---|---|---|---|---|
| IA (modelo de ML) | 1 de 1 | 40.0 s | 40.0 s | 40.0 s | 0 em 7 ensaios sem alerta |
| Regra de tendência (não é IA) | 1 de 1 | 30.0 s | 30.0 s | 30.0 s | 1 em 7 ensaios sem alerta |

**ATENÇÃO:** dados SIMULADOS. Estes números demonstram o método de avaliação; não são resultados da bancada. Repita com `--source real` depois dos ensaios físicos.
