# Rotta — Mobilidade Urbana no Grande Recife

Aplicação web full-stack voltada para mobilidade urbana, visualização de rotas e consulta de transporte público na **Região Metropolitana do Recife (RMR)**, integrando modais (ônibus, metrô, VLT/BRT e integrações), pontos de parada e consulta via API.

## Funcionalidades e Estado Atual

- **Mapa interativo com Leaflet:** exibição de rotas e pontos de integração sobre a Região Metropolitana do Recife, com filtros por modal e atualização do selo de status da API (`API conectada` quando há dados disponíveis na API).
- **API REST em FastAPI:** roteadores organizados por domínio (`rotas`, `linhas`, `pontos`), suporte a CORS e tratamento de erros do banco de dados.
- **Banco de dados MySQL (`rotta_dba`):** modelagem normalizada para modais, operadoras, tarifas, pontos, linhas, horários e itinerários, populada a partir do pacote GTFS organizado (`Rotta_Pacote_GTFS_Organizado.zip`).
- **Em andamento / próximos passos:** conexão completa da tela de comparação de rotas (`comparison.js`) ao endpoint de busca direta por origem e destino e refinamento de campos pendentes no pacote GTFS.

## Tecnologias Utilizadas

- **Frontend:** HTML5, CSS3, JavaScript e **Leaflet**.
- **Backend:** Python, **FastAPI**, **Uvicorn**, **PyMySQL** e **pandas** (para importação e normalização de dados GTFS).
- **Banco de Dados:** **MySQL** (`rotta_dba`).

## Estrutura do Repositório

```text
Rotta/
├── .gitignore
├── README.md
├── index.html
├── Frontend/
│   ├── index.html
│   ├── css/
│   ├── js/
│   │   ├── api.js
│   │   ├── app.js
│   │   └── map.js
│   └── pages/
│       └── home.js
├── Backend/
│   ├── main.py
│   ├── requirements.txt
│   ├── app/
│   │   ├── database.py
│   │   └── routers/
│   │       ├── linhas.py
│   │       ├── pontos.py
│   │       └── rotas.py
│   └── scripts/
│       └── importar_rotta.py
└── database/
    └── rotta-database.sql
