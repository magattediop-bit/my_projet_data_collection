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
                    'mileage': mileage, 'gearbox_type': gearbox_type, 'region_of_sale': region_of_sale
                })
            progress_bar.progress(
                (idx + 1) / total_pages,
                text=f"Scraping Gaaraas: Page {page}/{end_page}"
            )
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
    st.markdown(
        "• **Source 1:** [https://dakar-auto.com/senegal/voitures-4?&page=1]"
        "(https://dakar-auto.com/senegal/voitures-4?&page=1)"
    )
    st.markdown(
        "• **Source 2:** [https://www.gaaraas.com/fr/users/dakar-auto?page=2]"
        "(https://www.gaaraas.com/fr/users/dakar-auto?page=2)"
    )
    st.markdown("• **Engine:** Selenium + SQLite")

st.markdown("""
    <div class="hero-banner">
        <div class="hero-title">Senegal Automotive Market Intelligence</div>
        <div class="hero-subtitle">Multi-page Selenium scraping, automated data cleaning, SQLite persistence, and interactive market insights.</div>
    </div>
""", unsafe_allow_html=True)

if menu == "📊 Analytics Dashboard":
    dash_source = st.radio(
        "Select Market Dataset:",
        ["Source 1 — Dakar-Auto", "Source 2 — Gaaraas"],
        horizontal=True
    )

    if dash_source == "Source 1 — Dakar-Auto":
        df = load_from_db("dakar_auto_table")
        if df.empty:
            st.warning(
                "No records found in `dakar_auto_table`. "
                "Run the Live Scraper or place `dakar_auto_scraped-db.csv` in `data/`."
            )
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
                fig1 = px.bar(
                    top_b, x='Count', y='Brand', orientation='h',
                    title="Top 10 Most Listed Brands",
                    color='Count', color_continuous_scale='Blues'
                )
                fig1.update_layout(
                    yaxis={'categoryorder': 'total ascending'},
                    plot_bgcolor='white', paper_bgcolor='white'
                )
                st.plotly_chart(fig1, use_container_width=True)

            with c2:
                cat_c = fdf['vehile_category'].value_counts().reset_index()
                cat_c.columns = ['Category', 'Count']
                fig2 = px.pie(
                    cat_c, names='Category', values='Count',
                    title="Share by Vehicle Category", hole=0.45
                )
                fig2.update_layout(paper_bgcolor='white')
                st.plotly_chart(fig2, use_container_width=True)

            c3, c4 = st.columns(2)
            with c3:
                tr_c = fdf['transmission'].value_counts().reset_index()
                tr_c.columns = ['Transmission', 'Count']
                fig3 = px.bar(
                    tr_c, x='Transmission', y='Count',
                    title="Transmission Type Breakdown", color='Transmission'
                )
                fig3.update_layout(plot_bgcolor='white', paper_bgcolor='white', showlegend=False)
                st.plotly_chart(fig3, use_container_width=True)

            with c4:
                fl_c = fdf['fuel_type'].value_counts().reset_index()
                fl_c.columns = ['Fuel Type', 'Count']
                fig4 = px.bar(
                    fl_c, x='Fuel Type', y='Count',
                    title="Fuel Type Distribution", color='Fuel Type'
                )
                fig4.update_layout(plot_bgcolor='white', paper_bgcolor='white', showlegend=False)
                st.plotly_chart(fig4, use_container_width=True)

            p_clean = fdf[fdf['price'] <= 80_000_000]
            fig5 = px.histogram(
                p_clean, x='price', nbins=40,
                title="Price Distribution (Vehicles ≤ 80M FCFA)",
                labels={'price': 'Price (FCFA)'}
            )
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
                    st.caption(
                        f"🛣️ {row['mileage']:,.0f} km • "
                        f"⚙️ {row['transmission']} • ⛽ {row['fuel_type']}"
                    )

    else:
        df2 = load_from_db("gaaraas_table")
        if df2.empty:
            st.warning(
                "No records found in `gaaraas_table`. "
                "Run the Live Scraper or place `gaaraas_scraped2_db.csv` in `data/`."
            )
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
            render_kpi(k4, "Sale Regions", f"{fdf2['region_of_sale'].nunique()}", "Geographic coverage")

            st.write("")
            c1, c2 = st.columns(2)
            with c1:
                top_b2 = fdf2['brand'].value_counts().head(10).reset_index()
                top_b2.columns = ['Brand', 'Count']
                fig1 = px.bar(
                    top_b2, x='Count', y='Brand', orientation='h',
                    title="Top 10 Brands on Gaaraas",
                    color='Count', color_continuous_scale='Teal'
                )
                fig1.update_layout(
                    yaxis={'categoryorder': 'total ascending'},
                    plot_bgcolor='white', paper_bgcolor='white'
                )
                st.plotly_chart(fig1, use_container_width=True)

            with c2:
                gb_c = fdf2['gearbox_type'].value_counts().reset_index()
                gb_c.columns = ['Gearbox Type', 'Count']
                fig2 = px.pie(
                    gb_c, names='Gearbox Type', values='Count',
                    title="Gearbox Type Share", hole=0.45
                )
                fig2.update_layout(paper_bgcolor='white')
                st.plotly_chart(fig2, use_container_width=True)

            c3, c4 = st.columns(2)
            with c3:
                reg_c = fdf2['region_of_sale'].value_counts().reset_index()
                reg_c.columns = ['Region', 'Count']
                fig3 = px.bar(
                    reg_c, x='Region', y='Count',
                    title="Listings by Region of Sale", color='Region'
                )
                fig3.update_layout(plot_bgcolor='white', paper_bgcolor='white', showlegend=False)
                st.plotly_chart(fig3, use_container_width=True)

            with c4:
                fig4 = px.scatter(
                    fdf2, x='mileage', y='price', color='brand',
                    hover_data=['model', 'year'],
                    title="Price vs. Mileage Correlation by Brand"
                )
                fig4.update_layout(plot_bgcolor='white', paper_bgcolor='white')
                st.plotly_chart(fig4, use_container_width=True)

elif menu == "🕷️ Live Selenium Scraper":
    st.subheader("🕷️ Multi-Page Web Scraping (Selenium Only)")
    st.write(
        "Extract live listings across multiple pages, clean missing/duplicate entries "
        "automatically, and persist results into SQLite."
    )

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        source_choice = st.selectbox(
            "Target Website:",
            ["Source 1 — Dakar-Auto (dakar-auto.com)", "Source 2 — Gaaraas (gaaraas.com)"]
        )
    with col2:
        start_page = st.number_input("Start Page", min_value=1, max_value=2780, value=1)
    with col3:
        max_p = 2780 if "Dakar-Auto" in source_choice else 100
        end_page = st.number_input(
            "End Page", min_value=start_page, max_value=max_p,
            value=min(start_page + 1, max_p)
        )

    save_mode = st.radio(
        "SQLite Storage Strategy:",
        ["Append new rows to SQL table", "Replace SQL table with new scrape"],
        horizontal=True
    )

    if st.button("🚀 Launch Selenium Scraper", type="primary"):
        progress_bar = st.progress(0, text="Starting headless Chrome WebDriver...")
        try:
            if "Dakar-Auto" in source_choice:
                raw_scraped = scrape_dakar_auto(start_page, end_page, progress_bar)
                cleaned_scraped = clean_dakar_auto(raw_scraped)
                table_name = "dakar_auto_table"
            else:
                raw_scraped = scrape_gaaraas(start_page, end_page, progress_bar)
                cleaned_scraped = clean_gaaraas(raw_scraped)
                table_name = "gaaraas_table"

            progress_bar.empty()
            if not cleaned_scraped.empty:
                db_mode = "append" if "Append" in save_mode else "replace"
                save_to_db(cleaned_scraped, table_name, mode=db_mode)
                st.success(
                    f"Done! Scraped {len(raw_scraped)} raw records → "
                    f"Cleaned to {len(cleaned_scraped)} rows → Saved into `{table_name}`."
                )
                st.dataframe(cleaned_scraped, use_container_width=True)
                st.download_button(
                    "📥 Download Cleaned Dataset (CSV)",
                    cleaned_scraped.to_csv(index=False).encode('utf-8'),
                    f"{table_name}_cleaned.csv",
                    "text/csv"
                )
            else:
                st.warning("No listings were extracted for the selected page range.")
        except Exception as e:
            progress_bar.empty()
            st.error(f"Scraping error: {e}")

elif menu == "📦 Raw Data (Web Scraper)":
    st.subheader("📦 Uncleaned Datasets Collected via Web Scraper (No-Code Extension)")
    st.write(
        "Preview and download the raw, uncleaned CSV files exported directly "
        "from the Chrome Web Scraper extension."
    )

    tab1, tab2 = st.tabs([
        "🚘 Source 1 — Dakar-Auto (Raw)",
        "🚘 Source 2 — Gaaraas (Raw)"
    ])
    with tab1:
        raw_path_1 = "data/dakar_auto_webscraper.csv"
        if os.path.exists(raw_path_1):
            df_raw1 = pd.read_csv(raw_path_1)
            c1, c2 = st.columns(2)
            render_kpi(c1, "Raw Rows", f"{len(df_raw1):,}", "Uncleaned Web Scraper output")
            render_kpi(c2, "Raw Columns", f"{len(df_raw1.columns)}", "Original extension fields")
            st.write("")
            st.dataframe(df_raw1.head(100), use_container_width=True)
            st.download_button(
                "⬇️ Download Dakar-Auto Raw CSV",
                df_raw1.to_csv(index=False).encode('utf-8'),
                "dakar_auto_webscraper_raw.csv",
                "text/csv"
            )
        else:
            st.info("Place `dakar_auto_webscraper.csv` inside `data/` or upload it below:")
            up1 = st.file_uploader("Upload Dakar-Auto Raw CSV", type=["csv"], key="raw1")
            if up1:
                df_raw1 = pd.read_csv(up1)
                st.dataframe(df_raw1.head(100), use_container_width=True)
                st.download_button(
                    "⬇️ Download Dakar-Auto Raw CSV",
                    df_raw1.to_csv(index=False).encode('utf-8'),
                    "dakar_auto_webscraper_raw.csv",
                    "text/csv"
                )

    with tab2:
        raw_path_2 = "data/gaaraas-com_projet.csv"
        if os.path.exists(raw_path_2):
            df_raw2 = pd.read_csv(raw_path_2)
            c1, c2 = st.columns(2)
            render_kpi(c1, "Raw Rows", f"{len(df_raw2):,}", "Uncleaned Web Scraper output")
            render_kpi(c2, "Raw Columns", f"{len(df_raw2.columns)}", "Original extension fields")
            st.write("")
            st.dataframe(df_raw2.head(100), use_container_width=True)
            st.download_button(
                "⬇️ Download Gaaraas Raw CSV",
                df_raw2.to_csv(index=False).encode('utf-8'),
                "gaaraas_webscraper_raw.csv",
                "text/csv"
            )
        else:
            st.info("Place `gaaraas-com_projet.csv` inside `data/` or upload it below:")
            up2 = st.file_uploader("Upload Gaaraas Raw CSV", type=["csv"], key="raw2")
            if up2:
                df_raw2 = pd.read_csv(up2)
                st.dataframe(df_raw2.head(100), use_container_width=True)
                st.download_button(
                    "⬇️ Download Gaaraas Raw CSV",
                    df_raw2.to_csv(index=False).encode('utf-8'),
                    "gaaraas_webscraper_raw.csv",
                    "text/csv"
                )

elif menu == "🗄️ SQLite Database":
    st.subheader("🗄️ Connected SQLite Database (`auto_market.db`)")
    st.write("Inspect structured SQL tables storing the cleaned datasets for both sources.")

    table_choice = st.selectbox("Select Database Table:", ["dakar_auto_table", "gaaraas_table"])
    df_sql = load_from_db(table_choice)

    k1, k2 = st.columns(2)
    render_kpi(k1, "Stored Records", f"{len(df_sql):,}", f"Table: {table_choice}")
    render_kpi(k2, "Schema Fields", f"{len(df_sql.columns)}", ", ".join(df_sql.columns[:4]) + "...")

    st.write("")
    st.dataframe(df_sql.head(250), use_container_width=True)
    st.download_button(
        f"📥 Export `{table_choice}` as CSV",
        df_sql.to_csv(index=False).encode('utf-8'),
        f"{table_choice}.csv",
        "text/csv"
    )

elif menu == "📝 Evaluation Forms":
    st.subheader("📝 Application Evaluation Forms")
    st.write("Submit your feedback on this application via **Google Forms** or **KoboToolbox**.")

    GOOGLE_FORM_URL = (
        "https://docs.google.com/forms/d/e/"
        "1FAIpQLSe-AYlYak2u-WriqE4_UCFCEh1PkwUACHGxx51qfhseV-Gj8Q/"
        "viewform?usp=sharing&ouid=103597857546016356356"
    )
    KOBO_FORM_URL = "https://ee.kobotoolbox.org/x/qzufqA9J"

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Option 1 • Google Forms</div>
                <div class="kpi-value" style="font-size:1.25rem;">Google Evaluation Form</div>
                <div class="kpi-accent" style="margin-top:8px;">
                    <a href="{GOOGLE_FORM_URL}" target="_blank" style="text-decoration:none; font-weight:700; color:#1D4ED8;">↗ Open in a new browser tab</a>
                </div>
            </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Option 2 • KoboToolbox</div>
                <div class="kpi-value" style="font-size:1.25rem;">Kobo Evaluation Form</div>
                <div class="kpi-accent" style="margin-top:8px;">
                    <a href="{KOBO_FORM_URL}" target="_blank" style="text-decoration:none; font-weight:700; color:#0284C7;">↗ Open in a new browser tab</a>
                </div>
            </div>
        """, unsafe_allow_html=True)

    st.write("")
    form_tab1, form_tab2 = st.tabs([
        "📋 Google Forms (Embedded)",
        "📋 KoboToolbox (Embedded)"
    ])
    with form_tab1:
        st.components.v1.iframe(GOOGLE_FORM_URL, height=820, scrolling=True)
    with form_tab2:
        st.components.v1.iframe(KOBO_FORM_URL, height=820, scrolling=True)
