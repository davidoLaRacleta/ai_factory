# ai_factory
AI Factory


# Documentation

Architecture livrée

/workspace/
├── docker-compose.yml           ← Orchestre tout (OpenSearch, Postgres, Backend, Streamlit, Angular)
├── backend/                     ← FastAPI Python
│   ├── app/
│   │   ├── main.py              ← Point d'entrée, CORS, Prometheus
│   │   ├── core/
│   │   │   ├── config.py        ← Settings (DB, OpenSearch, LLM keys, coûts par modèle)
│   │   │   ├── database.py      ← SQLAlchemy async (SQLite/PostgreSQL)
│   │   │   └── security.py      ← JWT / bcrypt
│   │   ├── models/models.py     ← ORM: UseCase, Workflow, Execution, NodeLog, Prompt...
│   │   ├── schemas/schemas.py   ← Pydantic v2: DTOs + WorkflowDefinition + ConditionRule
│   │   ├── services/
│   │   │   ├── workflow_engine.py   ← ★ Moteur DAG (NetworkX + topological_generations)
│   │   │   ├── node_handlers.py    ← ★ Handlers async: llm, retriever, query_expansion...
│   │   │   ├── opensearch_service.py ← Recherche lexical/sémantique/hybride
│   │   │   └── monitoring_service.py ← Analytics SQL (coûts, tokens, par modèle)
│   │   └── api/routers/
│   │       ├── use_cases.py / workflows.py / executions.py
│   │       ├── monitoring.py / prompts.py / connectors.py / auth.py
│   └── examples/rag_workflow.yaml   ← Exemple RAG complet avec fallback conditionnel
├── streamlit_app/               ← Prototype rapide (5 pages)
│   ├── app.py + pages/
│   │   ├── 1_Use_Cases.py       ← CRUD use cases
│   │   ├── 2_Workflows.py       ← YAML editor + graph Plotly interactif
│   │   ├── 3_Monitoring.py      ← Dashboard coûts/tokens avec charts
│   │   ├── 4_Test_Workflow.py   ← Exécution + polling résultats + logs par noeud
│   │   └── 5_Prompts.py         ← Gestion + test rendu Jinja2
└── angular/                     ← App production Angular 18
    └── src/app/
        ├── core/
        │   ├── api.service.ts   ← Client HTTP typé pour tous les endpoints
        │   ├── models.ts        ← Interfaces TypeScript complètes
        │   └── auth.interceptor.ts
        └── features/
            ├── use-cases/       ← Grid de cards + CRUD
            ├── workflows/       ← Liste + éditeur YAML
            ├── workflow-editor/ ← ★ Graph SVG draggable + palette de noeuds + config panel
            ├── executions/      ← Run + polling + logs par noeud
            ├── monitoring/      ← KPIs + bar chart CSS + table par use case
            └── prompts/         ← CRUD + test de rendu Jinja2
Points clés de l'implémentation
Logique conditionnelle (coeur du moteur)

depends_on:
  - node_id: reranker
    conditions:
      - node_id: reranker
        field: output.count      # dot-notation sur le JSON de sortie
        operator: gt             # eq|ne|gt|lt|gte|lte|contains|length_gt|length_eq
        value: 0
    condition_logic: AND         # AND | OR entre les conditions
Le noeud llm_answer s'exécute seulement si des documents ont été trouvés, sinon fallback_llm prend le relais. Les noeuds non éligibles sont marqués skipped (pas failed).

Démarrage

cp backend/.env.example backend/.env   # Ajouter ANTHROPIC_API_KEY
docker compose up
# Backend API:  http://localhost:8000/docs
# Streamlit:    http://localhost:8501
# Angular:      http://localhost:4200