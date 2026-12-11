import os
import shutil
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

# ==========================================
# DATABASE INITIALIZATION (SQLite)
# ==========================================
DB_PATH = "auto_market.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS dakar_auto_table (
            brand TEXT, model TEXT, year INTEGER, condition TEXT,
            price REAL, mileage REAL, transmission TEXT, fuel_type TEXT,
            Owner TEXT, image_url TEXT, vehile_category TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS gaaraas_table (
            brand TEXT, model TEXT, year TEXT, price REAL,
            mileage REAL, gearbox_type TEXT, region_of_sale TEXT
        )
    ''')
    conn.commit()

    if c.execute("SELECT COUNT(*) FROM dakar_auto_table").fetchone()[0] == 0 and os.path.exists("data/dakar_auto_scraped-db.csv"):
        df1 = pd.read_csv("data/dakar_auto_scraped-db.csv")
        df1.columns = [col.strip() for col in df1.columns]
        df1.to_sql("dakar_auto_table", conn, if_exists="replace", index=False)

    if c.execute("SELECT COUNT(*) FROM gaaraas_table").fetchone()[0] == 0 and os.path.exists("data/gaaraas_scraped2_db.csv"):
        df2 = pd.read_csv("data/gaaraas_scraped2_db.csv")
        df2.columns = [col.strip() for col in df2.columns]
        df2.to_sql("gaaraas_table", conn, if_exists="replace", index=False)

    conn.close()

def save_to_db(df, table_name, mode="append"):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql(table_name, conn, if_exists=mode, index=False)
    conn.close()

def load_from_db(table_name):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()
    return df

init_db()

# ==========================================
# SELENIUM DRIVER & CLEANING PIPELINE
# ==========================================
def get_driver():
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")

    chromium_path = shutil.which("chromium") or shutil.which("chromium-browser")
    driver_path = shutil.which("chromedriver")

    if chromium_path and driver_path:
        opts.binary_location = chromium_path
        return webdriver.Chrome(service=Service(driver_path), options=opts)

    return webdriver.Chrome(options=opts)

def clean_dakar_auto(df):
    if df.empty:
        return df
    df.columns = [col.strip() for col in df.columns]
    df = df.drop_duplicates()
    for col in ['year', 'price', 'mileage']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    if df['price'].isnull().any():
        df['price'] = df['price'].fillna(df['price'].median())
    if df['mileage'].isnull().any():
        df['mileage'] = df['mileage'].fillna(df['mileage'].median())
    if df['year'].isnull().any():
        df['year'] = df['year'].fillna(df['year'].median()).astype(int)
    return df.reset_index(drop=True)

def clean_gaaraas(df):
    if df.empty:
        return df
    df.columns = [col.strip() for col in df.columns]
    df = df.drop_duplicates()
    for col in ['price', 'mileage']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    if df['price'].isnull().any():
        df['price'] = df['price'].fillna(df['price'].median())
    if df['mileage'].isnull().any():
        df['mileage'] = df['mileage'].fillna(df['mileage'].median())
    return df.reset_index(drop=True)

def scrape_dakar_auto(start_page, end_page, progress_bar):
    driver = get_driver()
    all_data = []
    total_pages = end_page - start_page + 1
    try:
        for idx, page in enumerate(range(start_page, end_page + 1)):
            driver.get(f"https://dakar-auto.com/senegal/voitures-4?&page={page}")
            time.sleep(1.5)
            containers = driver.find_elements(By.CSS_SELECTOR, 'div.listings-cards__list-item.mb-md-3.mb-3')
            for container in containers:
                try:
                    parts = container.find_element(By.CSS_SELECTOR, 'h2 a').get_attribute('title').split()
                    brand, model, year = parts[0], parts[1:-1][0], parts[-1]
                except Exception:
                    brand, model, year = None, None, None
                try:
                    condition = container.find_element(By.CSS_SELECTOR, 'small.badge.badge-pill.badge-primary.ml-2').text.split()[-1]
                except Exception:
                    condition = None
                try:
                    price = ''.join(container.find_element(By.CSS_SELECTOR, 'h3.listing-card__header__price.font-weight-bold.text-uppercase.mb-0').text.split()[:-2])
                except Exception:
                    price = None
                try:
                    mileage = container.find_element(By.CSS_SELECTOR, " .icon-road-perspective").find_element(By.XPATH, '../..').text.split()[0]
                except Exception:
                    mileage = None
                try:
                    transmission = container.find_element(By.CSS_SELECTOR, " .icon-gear-icon").find_element(By.XPATH, '../..').text
                except Exception:
                    transmission = None
                try:
                    fuel_type = container.find_element(By.CSS_SELECTOR, " .icon-fuel").find_element(By.XPATH, '../..').text
                except Exception:
                    fuel_type = None
                try:
                    owner = ' '.join(container.find_element(By.CSS_SELECTOR, 'p.time-author.m-0').text.split()[1:])
                except Exception:
                    owner = None
                try:
                    image_url = container.find_element(By.CSS_SELECTOR, 'img').get_attribute('src')
                except Exception:
                    image_url = None
                try:
                    raw_cat = container.find_element(By.CSS_SELECTOR, 'h4.listing-card__header__category.font-weight-lighter.mb-1').text
                    vehile_category = raw_cat.replace(condition if condition else '', '').strip()
                except Exception:
                    vehile_category = None

                all_data.append({
                    'brand': brand, 'model': model, 'year': year, 'condition': condition,
                    'price': price, 'mileage': mileage, 'transmission': transmission,
                    'fuel_type': fuel_type, 'Owner': owner, 'image_url': image_url,
                    'vehile_category': vehile_category
                })
            progress_bar.progress((idx + 1) / total_pages, text=f"Scraping Dakar-Auto: Page {page}/{end_page}")
    finally:
        driver.quit()
    return pd.DataFrame(all_data)

def scrape_gaaraas(start_page, end_page, progress_bar):
    driver = get_driver()
    all_data = []
    total_pages = end_page - start_page + 1
    try:
        for idx, page in enumerate(range(start_page, end_page + 1)):
            driver.get(f"https://www.gaaraas.com/fr/users/dakar-auto?page={page}")
            time.sleep(1.5)
            containers = driver.find_elements(By.CSS_SELECTOR, 'a.common-ad-card')
            for container in containers:
                try:
                    parts = container.find_element(By.CSS_SELECTOR, 'div h4').text.split()
                    year, brand, model = parts[0], parts[1:-1][0], parts[-1]
                except Exception:
                    brand, model, year = None, None, None
                try:
                    price = ''.join(container.find_element(By.CSS_SELECTOR, 'span.price').text.split())
                except Exception:
                    price = None
                try:
                    mileage = ''.join(container.find_element(By.CSS_SELECTOR, 'div.ad-vehicle-mileage').text.split()[1:][:-1])
                except Exception:
                    mileage = None
                try:
                    gearbox_type = container.find_element(
                        By.CSS_SELECTOR,
                        "img[src='https://gaaraas.com/assets/design/icons/transmission-xs-7c13fb8d43ee234f637f71d3910fc74ae8e558713ccb9fbdde19645bfb376907.svg']"
                    ).find_element(By.XPATH, '..').text
                except Exception:
                    gearbox_type = None
                try:
                    region_of_sale = container.find_element(By.CSS_SELECTOR, "div.location").text
                except Exception:
                    region_of_sale = None

                all_data.append({
                    'brand': brand, 'model': model, 'year': year, 'price': price,
                    'mileage': mileage, 'gearbox_type': gearbox_type, 'region_of_sale': region_of_sale
                })
            progress_bar.progress((idx + 1) / total_pages, text=f"Scraping Gaaraas: Page {page}/{end_page}")
    finally:
        driver.quit()
    return pd.DataFrame(all_data)

def render_kpi(col, label, value, accent=""):
    col.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-accent">{accent}</div>
        </div>
    """, unsafe_allow_html=True)

# ==========================================
# SIDEBAR & HERO BANNER
# ==========================================
with st.sidebar:
    st.markdown("## 🚘 AutoData Senegal")
    st.caption("Final Exam Project • Data Collection")
    st.markdown("---")
    menu = st.radio(
        "NAVIGATION",
        [
            "📊 Analytics Dashboard",
            "🕷️ Live Selenium Scraper",
            "📦 Raw Data (Web Scraper)",
            "🗄️ SQLite Database",
            "📝 Evaluation Forms"
        ]
    )
    st.markdown("---")
    st.markdown("### 📌 Data Sources")
    st.markdown("• **Source 1:** `dakar-auto.com`")
    st.markdown("• **Source 2:** `gaaraas.com`")
    st.markdown("• **Engine:** Selenium + SQLite")

st.markdown("""
    <div class="hero-banner">
        <div class="hero-title">Senegal Automotive Market Intelligence</div>
        <div class="hero-subtitle">Multi-page Selenium scraping, automated data cleaning, SQLite persistence, and interactive market insights.</div>
    </div>
""", unsafe_allow_html=True)

# ==========================================
# MODULE 1: ANALYTICS DASHBOARD
# ==========================================
if menu == "📊 Analytics Dashboard":
    dash_source = st.radio("Select Market Dataset:", ["Source 1 — Dakar-Auto", "Source 2 — Gaaraas"], horizontal=True)

    if dash_source == "Source 1 — Dakar-Auto":
        df = load_from_db("dakar_auto_table")
        if df.empty:
            st.warning("No records found in `dakar_auto_table`. Run the Live Scraper or place `dakar_auto_scraped-db.csv` in `data/`.")
        else:
            df.columns = [c.strip() for c in df.columns]
            with st.expander("🔍 Filter Listings (Brand, Condition, Fuel Type)", expanded=False):
                f1, f2, f3 = st.columns(3)
                brands = sorted(df['brand'].dropna().unique().tolist())
                sel_brands = f1.multiselect("Brand", brands, default=[])
                conditions = sorted(df['condition'].dropna().unique().tolist())
                sel_cond = f2.multiselect("Condition", conditions, default=conditions)
                fuels = sorted(df['fuel_type'].dropna().unique().tolist())
                sel_fuel = f3.multiselect("Fuel Type", fuels, default=fuels)

            fdf = df.copy()
            if sel_brands:
                fdf = fdf[fdf['brand'].isin(sel_brands)]
            if sel_cond:
                fdf = fdf[fdf['condition'].isin(sel_cond)]
            if sel_fuel:
                fdf = fdf[fdf['fuel_type'].isin(sel_fuel)]

            k1, k2, k3, k4 = st.columns(4)
            render_kpi(k1, "Total Listings", f"{len(fdf):,}", "Cleaned & deduplicated")
            render_kpi(k2, "Median Price", f"{fdf['price'].median():,.0f} F", "FCFA market median")
            render_kpi(k3, "Median Mileage", f"{fdf['mileage'].median():,.0f} km", "Odometer median")
            render_kpi(k4, "Car Brands", f"{fdf['brand'].nunique()}", "Distinct manufacturers")

            st.write("")
            c1, c2 = st.columns(2)
            with c1:
                top_b = fdf['brand'].value_counts().head(10).reset_index()
                top_b.columns = ['Brand', 'Count']
                fig1 = px.bar(top_b, x='Count', y='Brand', orientation='h', title="Top 10 Most Listed Brands", color='Count', color_continuous_scale='Blues')
                fig1.update_layout(yaxis={'categoryorder': 'total ascending'}, plot_bgcolor='white', paper_bgcolor='white')
                st.plotly_chart(fig1, use_container_width=True)

            with c2:
                cat_c = fdf['vehile_category'].value_counts().reset_index()
                cat_c.columns = ['Category', 'Count']
                fig2 = px.pie(cat_c, names='Category', values='Count', title="Share by Vehicle Category", hole=0.45)
                fig2.update_layout(paper_bgcolor='white')
                st.plotly_chart(fig2, use_container_width=True)

            c3, c4 = st.columns(2)
            with c3:
                tr_c = fdf['transmission'].value_counts().reset_index()
                tr_c.columns = ['Transmission', 'Count']
                fig3 = px.bar(tr_c, x='Transmission', y='Count', title="Transmission Type Breakdown", color='Transmission')
                fig3.update_layout(plot_bgcolor='white', paper_bgcolor='white', showlegend=False)
                st.plotly_chart(fig3, use_container_width=True)

            with c4:
                fl_c = fdf['fuel_type'].value_counts().reset_index()
                fl_c.columns = ['Fuel Type', 'Count']
                fig4 = px.bar(fl_c, x='Fuel Type', y='Count', title="Fuel Type Distribution", color='Fuel Type')
                fig4.update_layout(plot_bgcolor='white', paper_bgcolor='white', showlegend=False)
                st.plotly_chart(fig4, use_container_width=True)

            p_clean = fdf[fdf['price'] <= 80_000_000]
            fig5 = px.histogram(p_clean, x='price', nbins=40, title="Price Distribution (Vehicles ≤ 80M FCFA)", labels={'price': 'Price (FCFA)'})
            fig5.update_layout(plot_bgcolor='white', paper_bgcolor='white')
            st.plotly_chart(fig5, use_container_width=True)

            st.subheader("🚘 Featured Vehicle Showroom")
            sample_cars = fdf.dropna(subset=['image_url']).head(8)
            cols = st.columns(4)
            for idx, (_, row) in enumerate(sample_cars.iterrows()):
                with cols[idx % 4]:
                    st.image(row['image_url'], use_container_width=True)
                    st.markdown(f"**{row['brand']} {row['model']} ({row['year']})**")
                    st.markdown(f"💰 **{row['price']:,.0f} FCFA**")
                    st.caption(f"🛣️ {row['mileage']:,.0f} km • ⚙️ {row['transmission']} • ⛽ {row['fuel_type']}")

    else:
        df2 = load_from_db("gaaraas_table")
        if df2.empty:
            st.warning("No records found in `gaaraas_table`. Run the Live Scraper or place `gaaraas_scraped2_db.csv` in `data/`.")
        else:
            df2.columns = [c.strip() for c in df2.columns]
            with st.expander("🔍 Filter Gaaraas Listings", expanded=False):
                brands2 = sorted(df2['brand'].dropna().unique().tolist())
                sel_b2 = st.multiselect("Brand", brands2, default=[])

            fdf2 = df2[df2['brand'].isin(sel_b2)] if sel_b2 else df2.copy()

            k1, k2, k3, k4 = st.columns(4)
            render_kpi(k1, "Total Listings", f"{len(fdf2):,}", "Gaaraas source")
            render_kpi(k2, "Median Price", f"{fdf2['price'].median():,.0f} F", "FCFA market median")
            render_kpi(k3, "Median Mileage", f"{fdf2['mileage'].median():,.0f} km", "Odometer median")
            render_kpi
