"""Thin HTTP client wrapper for the GenAI Platform API."""

import os
import httpx
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")
API_PREFIX = f"{API_BASE}/api/v1"


def _headers() -> dict:
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def get(path: str, **params) -> dict | list:
    with httpx.Client(timeout=30) as c:
        r = c.get(f"{API_PREFIX}{path}", params=params, headers=_headers())
        r.raise_for_status()
        return r.json()


def post(path: str, data: dict) -> dict:
    with httpx.Client(timeout=60) as c:
        r = c.post(f"{API_PREFIX}{path}", json=data, headers=_headers())
        r.raise_for_status()
        return r.json()


def patch(path: str, data: dict) -> dict:
    with httpx.Client(timeout=30) as c:
        r = c.patch(f"{API_PREFIX}{path}", json=data, headers=_headers())
        r.raise_for_status()
        return r.json()


def delete(path: str) -> None:
    with httpx.Client(timeout=30) as c:
        r = c.delete(f"{API_PREFIX}{path}", headers=_headers())
        r.raise_for_status()
