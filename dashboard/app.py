
import streamlit as st
import pandas as pd
import plotly.express as px
from supabase import create_client

# =====================================================
# 1. KONFIGURASI
# =====================================================

st.set_page_config(
    page_title="Earthquake Data Platform",
    page_icon="🌍",
    layout="wide"
)

# =====================================================
# 2. KONEKSI SUPABASE
# =====================================================

@st.cache_data(ttl=300)
def load_data():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]

    supabase = create_client(url, key)

    rows = []
    start = 0
    batch_size = 1000

    while True:
        response = (
            supabase.table("earthquake_facts")
            .select("*")
            .order("event_time")
            .range(start, start + batch_size - 1)
            .execute()
        )

        batch = response.data
        rows.extend(batch)

        if len(batch) < batch_size:
            break

        start += batch_size

    data = pd.DataFrame(rows)

    if data.empty:
        return data

    data["time"] = pd.to_datetime(
        data["event_time"], utc=True
    )

    data["depth"] = data["depth_km"]
    data["country"] = data["location"].fillna("Unknown")
    data["alert"] = data["alert"].fillna("unknown")
    data["magnitude_category"] = data["magnitude_tier"]
    data["depth_category"] = data["depth_zone"]

    return data


try:
    df = load_data()
except Exception as e:
    st.error("Gagal mengambil data dari Supabase.")
    st.code(str(e))
    st.stop()

if df.empty:
    st.warning("Belum ada data gempa di database.")
    st.stop()

# =====================================================
# 3. HEADER
# =====================================================

st.title("🌍 Earthquake Data Platform")

st.markdown(
    "Dashboard pemantauan dan visualisasi data "
    "kejadian gempa bumi berbasis cloud data platform."
)

st.success(
    f"Terhubung dengan Supabase — {len(df):,} data gempa berhasil dimuat."
)

st.divider()

# =====================================================
# 4. SIDEBAR FILTER
# =====================================================

st.sidebar.title("🔎 Filter Data")
st.sidebar.caption("Gunakan filter untuk mengeksplorasi data.")

min_date = df["time"].min().date()
max_date = df["time"].max().date()

date_range = st.sidebar.date_input(
    "Rentang tanggal UTC",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

locations = sorted(df["country"].dropna().unique())

locations_selected = st.sidebar.multiselect(
    "Negara / Wilayah",
    options=locations,
    default=locations
)

magnitude_range = st.sidebar.slider(
    "Rentang magnitude",
    min_value=0.0,
    max_value=10.0,
    value=(
        float(df["magnitude"].min()),
        float(df["magnitude"].max())
    ),
    step=0.1
)

magnitude_options = [
    "Minor", "Light", "Moderate", "Strong"
]

magnitude_categories = st.sidebar.multiselect(
    "Kategori magnitude",
    options=magnitude_options,
    default=magnitude_options
)

depth_options = ["Shallow", "Intermediate", "Deep"]

depth_categories = st.sidebar.multiselect(
    "Kategori kedalaman",
    options=depth_options,
    default=depth_options
)

tsunami_filter = st.sidebar.selectbox(
    "Status tsunami",
    options=["Semua", "Ya", "Tidak"]
)

alert_options = sorted(df["alert"].dropna().unique())

alert_filter = st.sidebar.multiselect(
    "Alert",
    options=alert_options,
    default=alert_options
)

# =====================================================
# 5. FILTER DATA
# =====================================================

filtered_df = df.copy()

filtered_df = filtered_df[
    (filtered_df["time"].dt.date >= start_date)
    & (filtered_df["time"].dt.date <= end_date)
]

filtered_df = filtered_df[
    filtered_df["country"].isin(locations_selected)
]

filtered_df = filtered_df[
    (filtered_df["magnitude"] >= magnitude_range[0])
    & (filtered_df["magnitude"] <= magnitude_range[1])
]

filtered_df = filtered_df[
    filtered_df["magnitude_category"].isin(magnitude_categories)
]

filtered_df = filtered_df[
    filtered_df["depth_category"].isin(depth_categories)
]

if tsunami_filter == "Ya":
    filtered_df = filtered_df[filtered_df["tsunami"] == 1]
elif tsunami_filter == "Tidak":
    filtered_df = filtered_df[filtered_df["tsunami"] == 0]

filtered_df = filtered_df[
    filtered_df["alert"].isin(alert_filter)
]

# =====================================================
# 6. KPI
# =====================================================

st.subheader("📊 Ringkasan Data")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total Data Terfilter", f"{len(filtered_df):,}")

with col2:
    st.metric("Total Data Database", f"{len(df):,}")

with col3:
    average = (
        filtered_df["magnitude"].mean()
        if not filtered_df.empty else 0
    )
    st.metric("Rata-rata Magnitude", f"{average:.2f}")

with col4:
    tsunami_count = int(
        (filtered_df["tsunami"] == 1).sum()
    )
    st.metric("Potensi Tsunami", f"{tsunami_count:,}")

st.divider()

# =====================================================
# 7. TREN GEMPA
# =====================================================

st.subheader("📈 Tren Kejadian Gempa")

if not filtered_df.empty:
    trend_data = (
        filtered_df.assign(
            date=filtered_df["time"].dt.strftime("%Y-%m-%d")
        )
        .groupby("date")
        .size()
        .reset_index(name="total")
    )

    fig_trend = px.line(
        trend_data,
        x="date",
        y="total",
        markers=True,
        title="Jumlah Kejadian Berdasarkan Tanggal UTC",
        labels={
            "date": "Tanggal UTC",
            "total": "Jumlah Kejadian"
        }
    )

    st.plotly_chart(fig_trend, use_container_width=True)
else:
    st.info("Tidak ada data yang sesuai dengan filter.")

# =====================================================
# 8. DISTRIBUSI MAGNITUDE DAN DEPTH
# =====================================================

st.subheader("📉 Distribusi Magnitude dan Depth")

col1, col2 = st.columns(2)

with col1:
    if not filtered_df.empty:
        fig_magnitude = px.histogram(
            filtered_df,
            x="magnitude",
            nbins=20,
            title="Distribusi Magnitude"
        )
        st.plotly_chart(fig_magnitude, use_container_width=True)
    else:
        st.info("Tidak ada data magnitude.")

with col2:
    if not filtered_df.empty:
        fig_depth = px.histogram(
            filtered_df,
            x="depth",
            nbins=20,
            title="Distribusi Kedalaman Gempa",
            labels={"depth": "Depth (km)"}
        )
        st.plotly_chart(fig_depth, use_container_width=True)
    else:
        st.info("Tidak ada data depth.")

# =====================================================
# 9. WILAYAH
# =====================================================

st.subheader("🌎 Wilayah dengan Kejadian Terbanyak")

if not filtered_df.empty:
    region_data = (
        filtered_df.groupby("country")
        .size()
        .reset_index(name="total")
        .sort_values("total", ascending=False)
    )

    fig_region = px.bar(
        region_data,
        x="country",
        y="total",
        text="total",
        title="Jumlah Kejadian per Wilayah",
        labels={
            "country": "Wilayah",
            "total": "Jumlah Kejadian"
        }
    )

    st.plotly_chart(fig_region, use_container_width=True)
else:
    st.info("Tidak ada data wilayah.")

# =====================================================
# 10. PETA EPICENTER
# =====================================================

st.subheader("🗺️ Peta Persebaran Epicenter")

map_data = filtered_df.dropna(
    subset=["latitude", "longitude"]
)

if not map_data.empty:
    fig_map = px.scatter_geo(
        map_data,
        lat="latitude",
        lon="longitude",
        color="magnitude",
        size="magnitude",
        hover_name="country",
        hover_data={
            "magnitude": True,
            "depth": True,
            "time": True,
            "latitude": False,
            "longitude": False
        },
        color_continuous_scale="Turbo",
        projection="natural earth",
        title="Lokasi Epicenter Gempa"
    )

    fig_map.update_geos(
        showland=True,
        showcountries=True,
        showocean=True,
        oceancolor="LightBlue"
    )

    st.plotly_chart(fig_map, use_container_width=True)
else:
    st.info("Tidak ada lokasi yang dapat ditampilkan.")

# =====================================================
# 11. DATA EXPLORER
# =====================================================

st.subheader("📋 Data Explorer")

search_text = st.text_input(
    "Cari wilayah",
    placeholder="Contoh: Indonesia"
)

explorer_df = filtered_df.copy()

if search_text:
    explorer_df = explorer_df[
        explorer_df["country"].str.contains(
            search_text,
            case=False,
            na=False
        )
    ]

display_columns = [
    "event_id",
    "time",
    "country",
    "magnitude",
    "depth",
    "magnitude_category",
    "depth_category",
    "tsunami",
    "alert"
]

st.dataframe(
    explorer_df[display_columns],
    use_container_width=True,
    hide_index=True
)

st.caption(
    f"Menampilkan {len(explorer_df):,} dari "
    f"{len(filtered_df):,} data setelah filter."
)

# =====================================================
# 12. PIPELINE RUN HISTORY
# =====================================================

st.divider()
st.subheader("⚙️ Pipeline Run History")

try:
    supabase = create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )

    audit_response = (
        supabase.table("etl_audit")
        .select("*")
        .order("executed_at", desc=True)
        .limit(20)
        .execute()
    )

    audit_df = pd.DataFrame(audit_response.data)

    if not audit_df.empty:
        st.dataframe(
            audit_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Belum ada riwayat pipeline.")

except Exception as e:
    st.warning("Riwayat pipeline belum dapat dimuat.")
    st.caption(str(e))

# =====================================================
# 13. FOOTER
# =====================================================

st.divider()

st.caption(
    "Time-Windowed Cloud Data Platform | "
    "Dashboard & Cloud Deployment Engineer | Member 3"
)

st.caption(
    "Data bersumber dari USGS Earthquake API "
    "dan disimpan melalui Supabase."
)
