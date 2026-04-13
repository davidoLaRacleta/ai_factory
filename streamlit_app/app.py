"""
GenAI Platform — Streamlit Prototype
=====================================
Entry point / home page.
"""

import streamlit as st

st.set_page_config(
    page_title="GenAI Platform",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session defaults ──────────────────────────────────────────────────────────
if "token" not in st.session_state:
    st.session_state.token = None
if "selected_use_case" not in st.session_state:
    st.session_state.selected_use_case = None

# ── Sidebar nav ───────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🧠 GenAI Platform")
    st.caption("Prototype UI")
    st.divider()
    st.page_link("app.py", label="🏠 Home", icon="🏠")
    st.page_link("pages/1_Use_Cases.py", label="Use Cases", icon="📋")
    st.page_link("pages/2_Workflows.py", label="Workflows", icon="⚙️")
    st.page_link("pages/3_Monitoring.py", label="Monitoring", icon="📊")
    st.page_link("pages/4_Test_Workflow.py", label="Test Workflow", icon="🧪")
    st.page_link("pages/5_Prompts.py", label="Prompts", icon="📝")

# ── Home ──────────────────────────────────────────────────────────────────────
st.title("🧠 GenAI Platform")
st.subheader("Orchestration plateforme pour vos use cases GenAI")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Use Cases", "—", help="Nombre de use cases actifs")
with col2:
    st.metric("Workflows", "—", help="Workflows publiés")
with col3:
    st.metric("Exécutions (30j)", "—")
with col4:
    st.metric("Coût total (30j)", "—")

st.divider()

st.markdown("""
## Architecture de la plateforme

```
┌─────────────────────────────────────────────────────────────────────┐
│                          GenAI Platform                             │
├──────────────┬──────────────┬──────────────┬────────────────────────┤
│  Use Case    │  Workflow    │  Monitoring  │  Prompt Management     │
│  Management  │  Engine      │  & Costs     │                        │
├──────────────┴──────────────┴──────────────┴────────────────────────┤
│                        Node Handlers (API)                          │
│  LLM │ Retriever │ Query Expansion │ Reranker │ Transform │ HTTP    │
├──────────────────────────────┬──────────────────────────────────────┤
│   OpenSearch (Vector Store)  │   PostgreSQL (Metadata & Logs)       │
└──────────────────────────────┴──────────────────────────────────────┘
```

## Types de noeuds disponibles

| Noeud | Description |
|-------|-------------|
| `input` / `output` | Points d'entrée/sortie du workflow |
| `llm` | Appel LLM (Anthropic, OpenAI, Bedrock) |
| `retriever` | Recherche OpenSearch (lexical / sémantique / hybride) |
| `query_expansion` | Expansion de requête par LLM |
| `reranker` | Reranking des documents récupérés |
| `prompt` | Rendu de template Jinja2 |
| `transform` | Transformation de données (join, map, filter) |
| `http` | Appel API externe |
| `condition` | Noeud de branchement conditionnel |

## Logique conditionnelle

```yaml
depends_on:
  - node_id: retriever
    conditions:
      - node_id: retriever
        field: output.count       # chemin dot-notation
        operator: gt              # eq | ne | gt | lt | gte | lte |
        value: 0                  # contains | length_gt | length_eq
    condition_logic: AND          # AND | OR entre les conditions
```
""")
