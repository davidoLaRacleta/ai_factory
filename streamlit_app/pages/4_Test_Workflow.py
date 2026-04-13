"""Workflow testing / execution page."""

import streamlit as st
import json
import time
from utils.api_client import get, post

st.set_page_config(page_title="Test Workflow — GenAI Platform", layout="wide")
st.title("🧪 Tester un Workflow")

# ── Use case & workflow selection ─────────────────────────────────────────────
try:
    use_cases = get("/use-cases/")
except Exception as e:
    st.error(str(e))
    use_cases = []

if not use_cases:
    st.warning("Créez d'abord un Use Case et un Workflow.")
    st.stop()

col1, col2 = st.columns(2)
with col1:
    uc_map = {uc["name"]: uc["id"] for uc in use_cases}
    uc_name = st.selectbox("Use Case", list(uc_map.keys()))
    uc_id = uc_map[uc_name]

with col2:
    try:
        workflows = get(f"/use-cases/{uc_id}/workflows/")
        wf_map = {wf["name"]: wf["id"] for wf in workflows}
    except Exception:
        wf_map = {}

    if not wf_map:
        st.warning("Créez d'abord un workflow pour ce use case.")
        st.stop()

    wf_name = st.selectbox("Workflow", list(wf_map.keys()))
    wf_id = wf_map[wf_name]

# ── Input fields ──────────────────────────────────────────────────────────────
st.subheader("Inputs du workflow")
st.info("Les inputs sont passés à tous les noeuds comme variables Jinja2 disponibles.")

col_inp, col_extra = st.columns([2, 1])
with col_inp:
    query = st.text_area("query", placeholder="Quelle est la politique de confidentialité ?", height=100)
    extra_json = st.text_area(
        "Inputs supplémentaires (JSON)",
        value="{}",
        height=100,
        help='Exemple: {"language": "fr", "max_results": 5}',
    )

with col_extra:
    st.markdown("**Workflow sélectionné:**")
    try:
        wf_detail = next(w for w in workflows if w["id"] == wf_id)
        nodes = wf_detail["definition"].get("nodes", [])
        for n in nodes:
            node_type = n.get("type", "?")
            label = n.get("label") or n["id"]
            deps = n.get("depends_on", [])
            cond_icon = "🔀" if deps and any(d.get("conditions") for d in deps) else "➡️"
            st.write(f"{cond_icon} **{label}** `{node_type}`")
    except Exception:
        pass

# ── Run button ────────────────────────────────────────────────────────────────
if st.button("▶️ Lancer l'exécution", type="primary", disabled=not query):
    try:
        extra = json.loads(extra_json or "{}")
    except Exception:
        st.error("JSON invalide dans les inputs supplémentaires")
        st.stop()

    inputs = {"query": query, **extra}

    with st.spinner("Exécution en cours..."):
        try:
            exec_resp = post(
                f"/use-cases/{uc_id}/workflows/{wf_id}/executions/",
                {"inputs": inputs},
            )
            exec_id = exec_resp["id"]
            st.success(f"Exécution lancée (ID: `{exec_id}`)")

            # Poll for completion
            max_polls = 30
            for i in range(max_polls):
                time.sleep(2)
                exec_detail = get(
                    f"/use-cases/{uc_id}/workflows/{wf_id}/executions/{exec_id}"
                )
                status = exec_detail["status"]
                if status in ("success", "failed", "cancelled"):
                    break
                st.write(f"⏳ Statut: `{status}` (poll {i+1}/{max_polls})")

        except Exception as e:
            st.error(f"Erreur: {e}")
            st.stop()

    # ── Results ───────────────────────────────────────────────────────────────
    status_color = "🟢" if exec_detail["status"] == "success" else "🔴"
    st.subheader(f"{status_color} Résultat — {exec_detail['status'].upper()}")

    col_r1, col_r2, col_r3 = st.columns(3)
    col_r1.metric("Tokens IN",   exec_detail["total_input_tokens"])
    col_r2.metric("Tokens OUT",  exec_detail["total_output_tokens"])
    col_r3.metric("Coût (USD)",  f"${exec_detail['total_cost_usd']:.5f}")

    if exec_detail.get("error"):
        st.error(f"Erreur: {exec_detail['error']}")

    # Outputs
    if exec_detail.get("outputs"):
        st.subheader("Outputs finaux")
        for node_id, output in exec_detail["outputs"].items():
            with st.expander(f"📤 {node_id}"):
                if isinstance(output, dict) and "text" in output:
                    st.markdown(output["text"])
                else:
                    st.json(output)

    # Per-node logs
    st.subheader("Logs par noeud")
    node_logs = exec_detail.get("node_logs", [])
    for log in node_logs:
        status_icon = {"success": "✅", "failed": "❌", "skipped": "⏭️"}.get(log["status"], "❓")
        with st.expander(f"{status_icon} **{log['node_id']}** ({log['node_type']}) — {log['status']}"):
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Status", log["status"])
            col2.metric("Tokens IN", log["input_tokens"])
            col3.metric("Tokens OUT", log["output_tokens"])
            col4.metric("Durée", f"{log.get('duration_ms', 0)} ms")

            if log.get("model"):
                st.write(f"**Modèle:** {log['model']}")
            if log.get("error"):
                st.error(log["error"])
            if log.get("outputs"):
                st.write("**Output:**")
                out = log["outputs"]
                if isinstance(out, dict) and "text" in out:
                    st.markdown(out["text"])
                else:
                    st.json(out)

# ── Execution history ─────────────────────────────────────────────────────────
st.divider()
st.subheader("Historique des exécutions")
try:
    history = get(f"/use-cases/{uc_id}/workflows/{wf_id}/executions/", limit=10)
    for ex in history:
        icon = "🟢" if ex["status"] == "success" else ("🟡" if ex["status"] == "running" else "🔴")
        st.write(
            f"{icon} `{ex['id'][:8]}...` — {ex['status']} — "
            f"Tokens: {ex['total_input_tokens']+ex['total_output_tokens']:,} — "
            f"${ex['total_cost_usd']:.5f} — {ex['created_at'][:19]}"
        )
except Exception as e:
    st.error(str(e))
