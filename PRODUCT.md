# Product

## Platform

web

## Users

- **Quem apresenta:** estudante de Análise e Desenvolvimento de Sistemas (Campo Grande/MS) demonstrando o protótipo de bancada.
- **Quem assiste:** professor, banca e colegas, vendo a tela **no próprio notebook, de perto, em volta da bancada** (não em projetor). Público leigo em eletrônica e IA: precisa entender o que está acontecendo só de olhar.

## Product Purpose

Protótipo acadêmico de monitoramento de nível de água e sinalização de risco de alagamento, com o Córrego Segredo como referência territorial. Um sensor ultrassônico (HC-SR04) num ESP32 mede a distância até a água a cada 5 s; o sistema converte em nível, aplica limites fixos (atenção 8 cm, alerta 12 cm), estima a tendência e usa um modelo de IA pequeno, rodando no próprio ESP32, para dar **pré-alerta** antes de a água chegar ao alerta. O sucesso é a pessoa entender a cadeia sensor → nível → decisão → aviso e ver o aviso chegar antes do problema.

## Positioning

Aviso antecipado e honesto: a previsão roda no próprio dispositivo (funciona sem internet), a falha do sensor é mostrada como falha (nunca como nível zero) e a antecedência do aviso é medida em segundos em cada ensaio.

## Operating Context

- Página local `http://localhost:8000/explicar`, servida pelo backend FastAPI no notebook; sem CDN, sem internet obrigatória.
- Dados chegam pelo cabo USB (ponte serial) ou Wi-Fi; atualização a cada 2 s.
- Demonstração ao vivo: recipiente com água sendo enchido; ou simulador marcado como SIMULADO.

## Capabilities and Constraints

- Estados: NORMAL, ATENÇÃO, PRÉ-ALERTA (IA), ALERTA, FALHA, SEM ATUALIZAÇÃO.
- Mostra medidas brutas do sensor (5 por leitura), nível, velocidade, chance da IA e contribuição de cada dado, antecedência por ensaio, mensagem para moradores (Telegram opcional).
- Restrições de honestidade: não chamar regras de limiar de IA; dados simulados sempre rotulados; não apresentar como sistema operacional de previsão de alagamentos reais; não inventar medições ou taxas de acerto.
- JS/CSS puros, sem bibliotecas externas.

## Brand Commitments

Nenhuma identidade visual obrigatória (confirmado pelo usuário).

## Evidence on Hand

Leituras reais do ESP32 no banco local; ensaios simulados de demonstração. Ainda não há resultados de ensaios físicos com água: não fabricar.

## Product Principles

1. Entender sem explicação oral: cada número vem com o seu porquê.
2. Falha é visível e nunca se disfarça de normal.
3. IA é mostrada como o que é: uma chance calculada, com a sua origem e limitações.
4. O aviso às pessoas é o fim da cadeia e o ponto alto da demonstração.

## Accessibility & Inclusion

Leitura de perto em tela de notebook; contraste AA; estados não dependem só de cor (sempre com texto).
