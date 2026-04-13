"""Workflow management page with YAML editor and visual graph."""

import streamlit as st
import json
import yaml
import plotly.graph_objects as go
import networkx as nx
from utils.api_client import get, post, patch, delete

st.set_page_config(page_title="Workflows — GenAI Platform", layout="wide")
st.title("⚙️ Workflows")

# ── Node type colors ──────────────────────────────────────────────────────────
NODE_COLORS = {
    "input":           "#4CAF50",
    "output":          "#2196F3",
    "llm":             "#9C27B0",
    "retriever":       "#FF9800",
    "query_expansion": "#00BCD4",
    "reranker":        "#795548",
    "prompt":          "#607D8B",
    "transform":       "#009688",
    "http":            "#F44336",
    "condition":       "#FFC107",
}

EXAMPLE_YAML = open("/app/examples/rag_workflow.yaml").read() if __import__("os").path.exists("/app/examples/rag_workflow.yaml") else """\
name: "Mon Workflow RAG"
description: "Un workflow RAG simple"
version: "1.0.0"
nodes:
  - id: input
    type: input
    label: "Entrée"
    config: {}

  - id: retriever
    type: retriever
    label: "Récupération docs"
    config:
      index: knowledge_base
      top_k: 5
      search_type: hybrid
    depends_on:
      - node_id: input
        conditions: []

  - id: llm
    type: llm
    label: "Génération réponse"
    config:
      provider: anthropic
      model: claude-sonnet-4-6
      max_tokens: 1000
      system_prompt: "Tu es un assistant utile."
      prompt_template: |
        Contexte: {{ _node_results.retriever.output.documents }}
        Question: {{ query }}
    depends_on:
      - node_id: retriever
        conditions:
          - node_id: retriever
            field: output.count
            operator: gt
            value: 0
        condition_logic: AND

  - id: output
    type: output
    label: "Sortie"
    config: {}
    depends_on:
      - node_id: llm
        conditions: []

edges:
  - from: input
    to: retriever
  - from: retriever
    to: llm
  - from: llm
    to: output
"""


def build_graph_figure(definition: dict) -> go.Figure:
    """Build a Plotly figure from a workflow definition."""
    nodes = definition.get("nodes", [])
    edges = definition.get("edges", [])

    if not nodes:
        return go.Figure()

    # Build NetworkX graph for layout
    G = nx.DiGraph()
    for n in nodes:
        G.add_node(n["id"])
    for e in edges:
        G.add_edge(e.get("from", e.get("from_node", "")), e.get("to", e.get("to_node", "")))

    # Use custom positions if available, else spring layout
    positions = {}
    for n in nodes:
        if n.get("position"):
            positions[n["id"]] = (n["position"].get("x", 0), n["position"].get("y", 0))

    if not positions:
        try:
            pos = nx.nx_agraph.graphviz_layout(G, prog="dot")
        except Exception:
            pos = nx.spring_layout(G, seed=42)
        positions = {nid: (x, y) for nid, (x, y) in pos.items()}

    # Edge traces
    edge_traces = []
    for e in edges:
        src = e.get("from", e.get("from_node", ""))
        dst = e.get("to", e.get("to_node", ""))
        if src not in positions or dst not in positions:
            continue
        x0, y0 = positions[src]
        x1, y1 = positions[dst]
        edge_traces.append(go.Scatter(
            x=[x0, x1, None], y=[y0, y1, None],
            mode="lines",
            line=dict(width=2, color="#888"),
            hoverinfo="none",
        ))

    # Node trace
    node_ids = [n["id"] for n in nodes if n["id"] in positions]
    node_x = [positions[nid][0] for nid in node_ids]
    node_y = [positions[nid][1] for nid in node_ids]
    node_labels = []
    node_colors = []
    node_texts = []

    node_map = {n["id"]: n for n in nodes}
    for nid in node_ids:
        n = node_map[nid]
        label = n.get("label") or nid
        ntype = n.get("type", "")
        node_labels.append(label)
        node_colors.append(NODE_COLORS.get(ntype, "#607D8B"))
        deps = n.get("depends_on", [])
        cond_summary = ""
        for dep in deps:
            conds = dep.get("conditions", [])
            if conds:
                cond_summary += f"\nConditions from {dep['node_id']}:\n"
                for c in conds:
                    cond_summary += f"  {c['field']} {c['operator']} {c['value']}\n"
        node_texts.append(f"<b>{label}</b><br>Type: {ntype}{cond_summary}")

    node_trace = go.Scatter(
        x=node_x, y=node_y,
        mode="markers+text",
        text=node_labels,
        textposition="bottom center",
        hovertext=node_texts,
        hoverinfo="text",
        marker=dict(size=40, color=node_colors, line=dict(width=2, color="white")),
    )

    fig = go.Figure(
        data=edge_traces + [node_trace],
        layout=go.Layout(
            showlegend=False,
            hovermode="closest",
            margin=dict(b=20, l=5, r=5, t=40),
            height=450,
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            paper_bgcolor="#0e1117",
            plot_bgcolor="#0e1117",
            font=dict(color="white"),
        ),
    )
    return fig


# ── Use case selector ─────────────────────────────────────────────────────────
try:
    use_cases = get("/use-cases/")
except Exception:
    use_cases = []

if not use_cases:
    st.warning("Créez d'abord un Use Case dans la page 'Use Cases'.")
    st.stop()

uc_map = {uc["name"]: uc["id"] for uc in use_cases}
selected_uc_name = st.selectbox("Use Case", list(uc_map.keys()))
uc_id = uc_map[selected_uc_name]
st.session_state.selected_use_case = uc_id

tab_list, tab_create, tab_edit = st.tabs(["📋 Liste", "➕ Créer", "✏️ Éditeur"])

# ── Tab: List ─────────────────────────────────────────────────────────────────
with tab_list:
    try:
        workflows = get(f"/use-cases/{uc_id}/workflows/")
    except Exception as e:
        st.error(str(e))
        workflows = []

    if not workflows:
        st.info("Aucun workflow pour ce use case.")
    else:
        for wf in workflows:
            with st.expander(f"**{wf['name']}** — v{wf['version']} — `{wf['status']}`"):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(wf.get("description") or "Pas de description.")
                    # Show graph
                    try:
                        fig = build_graph_figure(wf["definition"])
                        st.plotly_chart(fig, use_container_width=True)
                    except Exception as e:
                        st.warning(f"Graph error: {e}")
                with col2:
                    st.write(f"**Noeuds:** {len(wf['definition'].get('nodes', []))}")
                    st.write(f"**Edges:** {len(wf['definition'].get('edges', []))}")
                    if st.button("🗑️ Supprimer", key=f"del_wf_{wf['id']}"):
                        delete(f"/use-cases/{uc_id}/workflows/{wf['id']}")
                        st.rerun()
                    if st.button("📋 Copier YAML", key=f"yaml_{wf['id']}"):
                        st.session_state[f"edit_yaml_{wf['id']}"] = True

                # YAML display
                if st.session_state.get(f"edit_yaml_{wf['id']}"):
                    try:
                        resp = get(f"/use-cases/{uc_id}/workflows/{wf['id']}/yaml")
                        st.code(resp["yaml"], language="yaml")
                    except Exception as e:
                        st.error(str(e))

# ── Tab: Create ───────────────────────────────────────────────────────────────
with tab_create:
    st.subheader("Nouveau workflow via YAML")
    col1, col2 = st.columns(2)
    with col1:
        wf_name = st.text_input("Nom du workflow", placeholder="Advanced RAG")
        wf_desc = st.text_area("Description", placeholder="Description...")
    with col2:
        st.markdown("**Légende des types de noeuds**")
        for ntype, color in NODE_COLORS.items():
            st.markdown(f"<span style='color:{color}'>●</span> `{ntype}`", unsafe_allow_html=True)

    yaml_input = st.text_area(
        "Définition YAML",
        value=EXAMPLE_YAML,
        height=400,
        help="Format YAML du workflow. Voir la documentation.",
    )

    col_prev, col_save = st.columns(2)
    with col_prev:
        if st.button("👁️ Prévisualiser le graph"):
            try:
                parsed = yaml.safe_load(yaml_input)
                fig = build_graph_figure(parsed)
                st.plotly_chart(fig, use_container_width=True)
                st.success(f"Workflow valide: {len(parsed.get('nodes',[]))} noeuds, {len(parsed.get('edges',[]))} edges")
            except Exception as e:
                st.error(f"YAML invalide: {e}")
    with col_save:
        if st.button("💾 Créer le workflow", type="primary"):
            try:
                wf = post(f"/use-cases/{uc_id}/workflows/", {
                    "name": wf_name or yaml.safe_load(yaml_input).get("name", "Workflow"),
                    "description": wf_desc or None,
                    "yaml_source": yaml_input,
                })
                st.success(f"Workflow **{wf['name']}** créé ✓")
                st.rerun()
            except Exception as e:
                st.error(f"Erreur: {e}")

# ── Tab: Visual editor ────────────────────────────────────────────────────────
with tab_edit:
    st.subheader("Éditeur visuel (prototype)")
    st.info("L'éditeur visuel complet est disponible dans l'application Angular. "
            "Ici vous pouvez modifier le JSON et visualiser le résultat.")

    try:
        workflows_edit = get(f"/use-cases/{uc_id}/workflows/")
    except Exception:
        workflows_edit = []

    if workflows_edit:
        wf_sel = st.selectbox("Sélectionner un workflow", [w["name"] for w in workflows_edit], key="edit_sel")
        wf_data = next((w for w in workflows_edit if w["name"] == wf_sel), None)
        if wf_data:
            json_edit = st.text_area(
                "Définition JSON",
                value=json.dumps(wf_data["definition"], indent=2, ensure_ascii=False),
                height=400,
            )
            if st.button("👁️ Visualiser"):
                try:
                    parsed = json.loads(json_edit)
                    fig = build_graph_figure(parsed)
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(str(e))
            if st.button("💾 Sauvegarder JSON"):
                try:
                    patch(f"/use-cases/{uc_id}/workflows/{wf_data['id']}", {"definition": json.loads(json_edit)})
                    st.success("Workflow mis à jour")
                except Exception as e:
                    st.error(str(e))
