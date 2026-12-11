import os
import sqlite3
import time
import pandas as pd
import plotly.express as px
import streamlit as st
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

st.set_page_config(
    page_title="Senegal Auto Market | Data & Analytics",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp { background-color: #F4F7FB; }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0F172A 0%, #1E293B 100%);
    }
    section[data-testid="stSidebar"] * { color: #F8FAFC !important; }
    section[data-testid="stSidebar"] a {
        color: #38BDF8 !important;
        text-decoration: underline !important;
        font-weight: 600;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] > label p {
        font-size: 1.05rem !important;
        font-weight: 800 !important;
        letter-spacing: 0.05em;
        margin-bottom: 0.5rem;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {
        padding: 0.35rem 0 !important;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p {
        font-size: 1.15rem !important;
        font-weight: 600 !important;
    }
    .hero-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1D4ED8 60%, #0EA5E9 100%);
        padding: 1.8rem 2.2rem;
        border-radius: 16px;
        color: white;
        box-shadow: 0 8px 20px rgba(29, 78, 216, 0.2);
        margin-bottom: 1.5rem;
    }
    .hero-title { font-size: 2rem; font-weight: 800; margin: 0; }
    .hero-subtitle { font-size: 1rem; opacity: 0.92; margin-top: 0.4rem; }
    .kpi-card {
        background: #FFFFFF;
        padding: 1.2rem 1.4rem;
        border-radius: 14px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 4px 10px rgba(15, 23, 42, 0.04);
    }
    .kpi-label { font-size: 0.8rem; font-weight: 700; color: #64748B; text-transform: uppercase; }
    .kpi-value { font-size: 1.65rem; font-weight: 800; color: #0F172A; margin-top: 0.25rem; }
    .kpi-accent { font-size: 0.78rem; color: #0284C7; margin-top: 0.2rem; }
</style>
""", unsafe_allow_html=True)
