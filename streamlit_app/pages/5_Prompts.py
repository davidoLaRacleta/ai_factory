"""Prompt management page."""

import streamlit as st
from utils.api_client import get, post, patch, delete

st.set_page_config(page_title="Prompts — GenAI Platform", layout="wide")
st.title("📝 Gestion des Prompts")

# ── Create ─────────────────────────────────────────────────────────────────────
with st.expander("➕ Créer un nouveau prompt"):
    with st.form("new_prompt"):
        col1, col2 = st.columns(2)
        with col1:
            p_name = st.text_input("Nom *", placeholder="rag_answer_fr")
            p_vars = st.text_input("Variables (virgule)", placeholder="query, context, language")
        with col2:
            p_desc = st.text_input("Description", placeholder="Prompt de réponse RAG en français")
            p_tags = st.text_input("Tags", placeholder="rag, french")
        p_template = st.text_area(
            "Template Jinja2 *",
            value="Contexte:\n{{ context }}\n\nQuestion: {{ query }}\n\nRéponse:",
            height=200,
        )
        if st.form_submit_button("Créer", type="primary"):
            try:
                prompt = post("/prompts/", {
                    "name": p_name,
                    "description": p_desc or None,
                    "template": p_template,
                    "variables": [v.strip() for v in p_vars.split(",") if v.strip()],
                    "tags": [t.strip() for t in p_tags.split(",") if t.strip()],
                })
                st.success(f"Prompt **{prompt['name']}** créé (v{prompt['version']}) ✓")
                st.rerun()
            except Exception as e:
                st.error(str(e))

st.divider()

# ── List & test ────────────────────────────────────────────────────────────────
try:
    prompts = get("/prompts/")
except Exception as e:
    st.error(str(e))
    prompts = []

if not prompts:
    st.info("Aucun prompt enregistré.")
else:
    for p in prompts:
        with st.expander(f"**{p['name']}** — v{p['version']} — `{', '.join(p.get('tags', []))}`"):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(p.get("description") or "Pas de description.")
                st.write(f"**Variables:** `{', '.join(p.get('variables', []))}`")
                st.code(p["template"], language="jinja2")
            with col2:
                if st.button("🗑️ Supprimer", key=f"del_p_{p['id']}"):
                    delete(f"/prompts/{p['id']}")
                    st.rerun()

            # Test rendering
            st.write("**Tester le rendu:**")
            vars_input = {}
            for var in p.get("variables", []):
                vars_input[var] = st.text_input(f"`{var}`", key=f"var_{p['id']}_{var}")
            if st.button("🔍 Rendre", key=f"render_{p['id']}"):
                try:
                    result = post(f"/prompts/{p['id']}/render", vars_input)
                    st.code(result["rendered"])
                except Exception as e:
                    st.error(str(e))
