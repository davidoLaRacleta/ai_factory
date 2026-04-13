"""Monitoring & cost dashboard."""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from utils.api_client import get

st.set_page_config(page_title="Monitoring — GenAI Platform", layout="wide")
st.title("📊 Monitoring & Coûts")

# ── Period selector ───────────────────────────────────────────────────────────
period = st.selectbox("Période", [7, 14, 30, 90], index=2, format_func=lambda d: f"{d} derniers jours")

try:
    data = get("/monitoring/dashboard", period_days=period)
except Exception as e:
    st.error(f"Impossible de charger les données: {e}")
    st.stop()

# ── KPI cards ─────────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Exécutions totales",    data["total_executions"])
c2.metric("Réussies",              data["successful_executions"],
          delta=f"{data['successful_executions']}/{data['total_executions']}")
c3.metric("Échouées",              data["failed_executions"])
c4.metric("Tokens totaux",
          f"{(data['total_input_tokens'] + data['total_output_tokens']):,}")
c5.metric("Coût total",            f"${data['total_cost_usd']:.4f}")

st.divider()

col_left, col_right = st.columns(2)

# ── Daily costs chart ─────────────────────────────────────────────────────────
with col_left:
    st.subheader("Coût quotidien (USD)")
    daily = data.get("daily_costs", [])
    if daily:
        df_daily = pd.DataFrame(daily)
        fig = px.bar(df_daily, x="date", y="cost_usd",
                     color_discrete_sequence=["#7C3AED"],
                     labels={"cost_usd": "Coût (USD)", "date": "Date"})
        fig.update_layout(margin=dict(t=10), plot_bgcolor="#0e1117", paper_bgcolor="#0e1117",
                          font_color="white")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas de données")

# ── By use case ───────────────────────────────────────────────────────────────
with col_right:
    st.subheader("Coût par Use Case")
    by_uc = data.get("by_use_case", [])
    if by_uc:
        df_uc = pd.DataFrame(by_uc)
        fig2 = px.pie(df_uc, names="use_case_name", values="total_cost_usd",
                      color_discrete_sequence=px.colors.qualitative.Pastel)
        fig2.update_layout(margin=dict(t=10), paper_bgcolor="#0e1117", font_color="white")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Pas de données")

st.divider()

# ── Table per use case ────────────────────────────────────────────────────────
st.subheader("Détail par Use Case")
if by_uc:
    df_table = pd.DataFrame(by_uc).rename(columns={
        "use_case_name": "Use Case",
        "total_executions": "Exécutions",
        "total_input_tokens": "Tokens IN",
        "total_output_tokens": "Tokens OUT",
        "total_cost_usd": "Coût (USD)",
    })
    df_table["Coût (USD)"] = df_table["Coût (USD)"].apply(lambda x: f"${x:.4f}")
    st.dataframe(df_table.drop(columns=["use_case_id"]), use_container_width=True)

    # Drill-down
    st.subheader("Drill-down par Use Case")
    uc_names = [r["use_case_name"] for r in by_uc]
    if uc_names:
        selected_uc = st.selectbox("Use Case", uc_names)
        sel_uc_id = next(r["use_case_id"] for r in by_uc if r["use_case_name"] == selected_uc)
        try:
            uc_stats = get(f"/monitoring/use-cases/{sel_uc_id}", period_days=period)
            col1, col2, col3 = st.columns(3)
            col1.metric("Exécutions", uc_stats["total_executions"])
            col2.metric("Tokens IN", f"{uc_stats['total_input_tokens']:,}")
            col3.metric("Tokens OUT", f"{uc_stats['total_output_tokens']:,}")

            by_model = uc_stats.get("by_model", [])
            if by_model:
                st.subheader("Par modèle")
                df_model = pd.DataFrame(by_model)
                fig3 = px.bar(df_model, x="model", y="cost_usd",
                              color="model",
                              labels={"cost_usd": "Coût (USD)", "model": "Modèle"})
                fig3.update_layout(plot_bgcolor="#0e1117", paper_bgcolor="#0e1117", font_color="white")
                st.plotly_chart(fig3, use_container_width=True)
        except Exception as e:
            st.error(str(e))
else:
    st.info("Lancez des exécutions pour voir les métriques.")
