"""Use Case management page."""

import streamlit as st
import pandas as pd
from utils.api_client import get, post, patch, delete
import httpx

st.set_page_config(page_title="Use Cases — GenAI Platform", layout="wide")
st.title("📋 Use Cases")

# ── Helpers ───────────────────────────────────────────────────────────────────

def load_use_cases():
    try:
        return get("/use-cases/")
    except Exception as e:
        st.error(f"API error: {e}")
        return []


# ── Create new use case ───────────────────────────────────────────────────────
with st.expander("➕ Créer un nouveau Use Case", expanded=False):
    with st.form("create_uc"):
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Nom *", placeholder="RAG Juridique")
            client = st.text_input("Client", placeholder="Acme Corp")
        with col2:
            project = st.text_input("Projet", placeholder="Q2-2025")
            tags_raw = st.text_input("Tags (virgule)", placeholder="rag, juridique, production")
        description = st.text_area("Description", placeholder="Description du use case...")
        submitted = st.form_submit_button("Créer", type="primary")
        if submitted and name:
            try:
                uc = post("/use-cases/", {
                    "name": name,
                    "client": client or None,
                    "project": project or None,
                    "description": description or None,
                    "tags": [t.strip() for t in tags_raw.split(",") if t.strip()],
                })
                st.success(f"Use case **{uc['name']}** créé ✓")
                st.rerun()
            except Exception as e:
                st.error(f"Erreur: {e}")

st.divider()

# ── List use cases ────────────────────────────────────────────────────────────
use_cases = load_use_cases()

if not use_cases:
    st.info("Aucun use case. Créez-en un ci-dessus.")
else:
    # Filter bar
    col1, col2 = st.columns([3, 1])
    with col1:
        search = st.text_input("🔍 Rechercher", placeholder="Nom, client, tag...")
    with col2:
        status_filter = st.selectbox("Statut", ["Tous", "active", "inactive", "archived"])

    filtered = [
        uc for uc in use_cases
        if (not search or search.lower() in uc["name"].lower()
            or search.lower() in (uc.get("client") or "").lower())
        and (status_filter == "Tous" or uc.get("status") == status_filter)
    ]

    # Table view
    if filtered:
        df = pd.DataFrame([{
            "Nom": uc["name"],
            "Client": uc.get("client", "—"),
            "Projet": uc.get("project", "—"),
            "Tags": ", ".join(uc.get("tags") or []),
            "Statut": uc.get("status", "active"),
            "Créé le": uc["created_at"][:10],
            "ID": uc["id"],
        } for uc in filtered])

        selected = st.dataframe(
            df.drop(columns=["ID"]),
            use_container_width=True,
            on_select="rerun",
            selection_mode="single-row",
        )

        # Detail / Edit panel
        if selected and selected.selection.rows:
            idx = selected.selection.rows[0]
            uc = filtered[idx]
            st.session_state.selected_use_case = uc["id"]

            st.subheader(f"Détail — {uc['name']}")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.write(f"**Client:** {uc.get('client', '—')}")
                st.write(f"**Projet:** {uc.get('project', '—')}")
            with col2:
                st.write(f"**Statut:** {uc.get('status')}")
                st.write(f"**Tags:** {', '.join(uc.get('tags') or [])}")
            with col3:
                if st.button("🗑️ Supprimer", key=f"del_{uc['id']}"):
                    try:
                        delete(f"/use-cases/{uc['id']}")
                        st.success("Supprimé")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
                if st.button("📊 Voir Stats", key=f"stats_{uc['id']}"):
                    try:
                        stats = get(f"/use-cases/{uc['id']}/stats")
                        st.json(stats)
                    except Exception as e:
                        st.error(str(e))

            # Edit form
            with st.expander("✏️ Modifier"):
                with st.form(f"edit_{uc['id']}"):
                    new_name = st.text_input("Nom", value=uc["name"])
                    new_desc = st.text_area("Description", value=uc.get("description") or "")
                    new_status = st.selectbox("Statut", ["active", "inactive", "archived"],
                                              index=["active", "inactive", "archived"].index(uc.get("status", "active")))
                    if st.form_submit_button("Sauvegarder"):
                        try:
                            patch(f"/use-cases/{uc['id']}", {"name": new_name, "description": new_desc, "status": new_status})
                            st.success("Mis à jour")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))
