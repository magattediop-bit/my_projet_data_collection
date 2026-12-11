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
        font-size: 1.05rem !important;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] > label p {
        font-size: 1.15rem !important;
        font-weight: 800 !important;
        letter-spacing: 0.05em;
        margin-bottom: 0.5rem;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label {
        padding: 0.5rem 0 !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label div[data-testid="stMarkdownContainer"] p,
    section[data-testid="stSidebar"] div[role="radiogroup"] label p,
    section[data-testid="stSidebar"] div[role="radiogroup"] label span {
        font-size: 1.35rem !important;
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

    has_df1 = c.execute("SELECT COUNT(*) FROM dakar_auto_table").fetchone()[0] > 0
    if not has_df1 and os.path.exists("data/dakar_auto_scraped-db.csv"):
        df1 = pd.read_csv("data/dakar_auto_scraped-db.csv")
        df1.columns = [col.strip() for col in df1.columns]
        df1.to_sql("dakar_auto_table", conn, if_exists="replace", index=False)

    has_df2 = c.execute("SELECT COUNT(*) FROM gaaraas_table").fetchone()[0] > 0
    if not has_df2 and os.path.exists("data/gaaraas_scraped2_db.csv"):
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


def get_driver():
    opts = Options()
    opts.add_argument("--headless")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    if os.path.exists("/usr/bin/chromium"):
        opts.binary_location = "/usr/bin/chromium"
        return webdriver.Chrome(service=Service("/usr/bin/chromedriver"), options=opts)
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
            containers = driver.find_elements(
                By.CSS_SELECTOR, 'div.listings-cards__list-item.mb-md-3.mb-3'
            )
            for container in containers:
                try:
                    title_el = container.find_element(By.CSS_SELECTOR, 'h2 a')
                    parts = title_el.get_attribute('title').split()
                    brand, model, year = parts[0], parts[1:-1][0], parts[-1]
                except Exception:
                    brand, model, year = None, None, None

                try:
                    cond_sel = 'small.badge.badge-pill.badge-primary.ml-2'
                    condition = container.find_element(By.CSS_SELECTOR, cond_sel).text.split()[-1]
                except Exception:
                    condition = None

                try:
                    p_sel = 'h3.listing-card__header__price.font-weight-bold.text-uppercase.mb-0'
                    price_text = container.find_element(By.CSS_SELECTOR, p_sel).text
                    price = ''.join(price_text.split()[:-2])
                except Exception:
                    price = None

                try:
                    m_el = container.find_element(By.CSS_SELECTOR, " .icon-road-perspective")
                    mileage = m_el.find_element(By.XPATH, '../..').text.split()[0]
                except Exception:
                    mileage = None

                try:
                    t_el = container.find_element(By.CSS_SELECTOR, " .icon-gear-icon")
                    transmission = t_el.find_element(By.XPATH, '../..').text
                except Exception:
                    transmission = None

                try:
                    f_el = container.find_element(By.CSS_SELECTOR, " .icon-fuel")
                    fuel_type = f_el.find_element(By.XPATH, '../..').text
                except Exception:
                    fuel_type = None

                try:
                    own_text = container.find_element(By.CSS_SELECTOR, 'p.time-author.m-0').text
                    owner = ' '.join(own_text.split()[1:])
                except Exception:
                    owner = None

                try:
                    image_url = container.find_element(By.CSS_SELECTOR, 'img').get_attribute('src')
                except Exception:
                    image_url = None

                try:
                    c_sel = 'h4.listing-card__header__category.font-weight-lighter.mb-1'
                    raw_cat = container.find_element(By.CSS_SELECTOR, c_sel).text
                    vehile_category = raw_cat.replace(condition if condition else '', '').strip()
                except Exception:
                    vehile_category = None

                all_data.append({
                    'brand': brand, 'model': model, 'year': year, 'condition': condition,
                    'price': price, 'mileage': mileage, 'transmission': transmission,
                    'fuel_type': fuel_type, 'Owner': owner, 'image_url': image_url,
                    'vehile_category': vehile_category
                })
            progress_bar.progress(
                (idx + 1) / total_pages,
                text=f"Scraping Dakar-Auto: Page {page}/{end_page}"
            )
    finally:
        driver.quit()
    return pd.DataFrame(all_data)


def scrape_gaaraas(start_page, end_page, progress_bar):
    driver = get_driver()
    all_data = []
    total_pages = end_page - start_page + 1
    icon_src = (
        "https://gaaraas.com/assets/design/icons/"
        "transmission-xs-7c13fb8d43ee234f637f71d3910fc74ae8e558713ccb9fbdde19645bfb376907.svg"
    )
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
                    m_txt = container.find_element(By.CSS_SELECTOR, 'div.ad-vehicle-mileage').text
                    mileage = ''.join(m_txt.split()[1:][:-1])
                except Exception:
                    mileage = None

                try:
                    gb_el = container.find_element(By.CSS_SELECTOR, f"img[src='{icon_src}']")
                    gearbox_type = gb_el.find_element(By.XPATH, '..').text
                except Exception:
                    gearbox_type = None

                try:
                    region_of_sale = container.find_element(By.CSS_SELECTOR, "div.location").text
                except Exception:
                    region_of_sale = None

                all_data.append({
                    'brand': brand, 'model': model, 'year': year, 'price': price,
                    'mileage': mileage,
