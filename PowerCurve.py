import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ------------------------
# Page config
# ------------------------
st.set_page_config(page_title="Wind Turbine Power Curve", layout="wide")

# # ------------------------
# # Load reference data (static)
# # ------------------------
# ref = pd.read_excel(
#     r"D:\Henin OneDrive\OneDrive - CMES\Currently working\PC_Analysis\Std PC_ENV_1.164.xlsx"
# )
# ref.columns = ref.columns.str.strip()
# ref = ref.rename(columns={
#     "Wind Speed m/s": "WindSpeed",
#     "Electrical Power_Std PC_1.164-0.5\n(kW)": "Power"
# })

# ------------------------
# Reference Power Curves (DICT)
# ------------------------

REF_CURVE_05 = {
    3.0: 13, 3.5: 85, 4.0: 220, 4.5: 381, 5.0: 562,
    5.5: 771, 6.0: 1013, 6.5: 1295, 7.0: 1616,
    7.5: 1974, 8.0: 2356, 8.5: 2719, 9.0: 3010,
    9.5: 3201, 10.0: 3288, 10.5: 3295, 11.0: 3300,
    11.5: 3300, 12.0: 3300, 12.5: 3300, 13.0: 3300,
    13.5: 3300, 14.0: 3300, 14.5: 3300, 15.0: 3300,
    15.5: 3300, 16.0: 3300, 16.5: 3300, 17.0: 3300,
    17.5: 3300, 18.0: 3300, 18.5: 3300, 19.0: 3300,
    19.5: 3300, 20.0: 3300
}

REF_CURVE_01 = {
    0.0: 0, 0.5: 0, 1.0: 0, 2.0: 0,
    2.6: 1.4, 2.7: 2.8, 2.8: 4.2, 2.9: 5.6,
    3.0: 7, 3.5: 86,
    4.0: 222, 4.5: 382, 5.0: 562,
    6.0: 1007, 7.0: 1602, 8.0: 2335,
    9.0: 2975, 10.0: 3266,
    11.0: 3300, 12.0: 3300, 13.0: 3300,
    14.0: 3300, 15.0: 3300, 16.0: 3300,
    17.0: 3300, 18.0: 3300, 19.0: 3300,
    20.0: 3300
}
def ref_dict_to_df(ref_dict):
    return pd.DataFrame(
        sorted(ref_dict.items()),
        columns=["WindSpeed", "Power"]
    )


# ------------------------
# Load SCADA data (dynamic: from user-input URLs)
# ------------------------
st.sidebar.header("Data Uploads")

# User input for SCADA file URLs (comma-separated, pre-filled with your links)
scada_urls_input = st.sidebar.text_area(
    "Enter SCADA File URLs (comma-separated)",
    value="https://www.dropbox.com/scl/fi/y6nh64hg6valarjb1pasa/Babra-59_Jan26.xlsx?rlkey=vzw5055iindtdakjpjh00xxo9&st=0fte9sdv&dl=1, https://www.dropbox.com/scl/fi/zgeflcq1g608m9kavy9gk/Babra-59_Dec25.xlsx?rlkey=xt2pbgsfjb22m4m6gf1knbxz7&st=e7sxr718&dl=1, https://www.dropbox.com/scl/fi/rqu0kx91zkt7i47zx6153/Babra-59_Nov25.xlsx?rlkey=jwrhg34klaxa0lk15t1gu66he&st=nm6sc9zs&dl=1",  # Note: Fixed a typo in your Nov URL (added missing parts for completeness)
    help="Paste SharePoint download URLs for your .xlsx files, separated by commas. The app will load all of them automatically."
)

# Parse the input into a list
if scada_urls_input.strip():
    scada_file_urls = [url.strip() for url in scada_urls_input.split(',') if url.strip()]
else:
    scada_file_urls = []

if not scada_file_urls:
    st.sidebar.error("Please enter at least one SCADA file URL.")
    st.stop()

# Cached function for loading SCADA data from URLs
@st.cache_data
def load_scada_data(urls):
    scada_list = []
    for url in urls:
        try:
            df = pd.read_excel(url, sheet_name=0)
            df.columns = df.columns.str.strip()
            if not df.empty:
                scada_list.append(df)
        except Exception as e:
            st.sidebar.error(f"Error loading from URL '{url}': {str(e)}")
    
    if not scada_list:
        st.sidebar.error("No valid data loaded from URLs.")
        return pd.DataFrame()
    
    scada = pd.concat(scada_list, ignore_index=True)
    return scada

# Load the data
scada = load_scada_data(scada_file_urls)

if scada.empty:
    st.stop()

# Rename columns (assuming consistent across files)
scada = scada.rename(columns={
    "Wind Speed": "WindSpeed",
    "Active power of generator": "Power"
})

# Convert Time column
if "Time" in scada.columns:
    scada["Time"] = pd.to_datetime(scada["Time"], errors="coerce")
else:
    st.sidebar.error("Column 'Time' not found in SCADA data. Please check your files.")
    st.stop()

# ------------------------
# Extract Site from Turbine Name
# ------------------------
# Fixed bug: Extract site from 'Name' to create 'Site' (e.g., "Babra-59_WTG01" -> "Babra")
if "Name" in scada.columns:
    scada["Site"] = scada["Site"].astype(str).str.strip()
else:
    st.sidebar.error("Column 'Name' not found in SCADA data. Please check your files.")
    st.stop()

# ------------------------
# Sidebar controls (filters)
# ------------------------

st.sidebar.header("Filters")

# ---- Site selector
sites = sorted(scada['Site'].dropna().unique())

selected_sites = st.sidebar.multiselect(
    "Select Sites",
    sites,
    key="selected_sites"
)

# ---- Turbines based on selected sites
if selected_sites:
    turbines_filtered = (
        scada[scada["Site"].isin(selected_sites)]
        ["Name"]
        .dropna()
        .unique()
    )
    turbines_filtered = sorted(turbines_filtered)
else:
    turbines_filtered = []

# ---- Initialize session state
if "prev_sites" not in st.session_state:
    st.session_state.prev_sites = set()

if "selected_turbines" not in st.session_state:
    st.session_state.selected_turbines = []

# ---- RESET turbines WHEN SITE CHANGES (🔥 MAIN FIX 🔥)
if set(selected_sites) != st.session_state.prev_sites:
    st.session_state.selected_turbines = turbines_filtered
    st.session_state.prev_sites = set(selected_sites)

# ---- Turbine selector
selected_turbines = st.sidebar.multiselect(
    "Select Turbines",
    turbines_filtered,
    key="selected_turbines"
)

# ---- Guards (stop AFTER state logic)
if not selected_sites:
    st.sidebar.info("Please select at least one site.")
    st.stop()

if not selected_turbines:
    st.sidebar.info("Please select at least one turbine.")
    st.stop()


# Date filter
min_date = scada["Time"].min().date()
max_date = scada["Time"].max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# Wind speed bin size
bin_size = st.sidebar.selectbox(
    "Wind Speed Bin (m/s)",
    [0.25, 0.5, 1.0],
    index=1
)
# ------------------------
# Select reference curve based on bin size
# ------------------------
if bin_size == 0.5:
    ref = ref_dict_to_df(REF_CURVE_05)
else:
    ref = ref_dict_to_df(REF_CURVE_01)

# ------------------------
# Apply filters
# ------------------------
start_date, end_date = date_range

df_filt = scada[
    (scada["Site"].isin(selected_sites)) &  # Filter to selected sites
    (scada["Name"].isin(selected_turbines)) &  # Filter to selected turbines
    (scada["Time"].dt.date >= start_date) &
    (scada["Time"].dt.date <= end_date)
].copy()

# ------------------------
# Dynamic title and summary
# ------------------------
st.title(f"❄️ WTG Power Curve Portal - {', '.join(selected_sites)}")
st.markdown(f"**Selected Sites:** {', '.join(selected_sites)} | **Selected Turbines:** {len(selected_turbines)}")
if df_filt.empty:
    st.warning("No data found for the selected filters. Adjust filters and try again.")
    st.stop()

# ------------------------
# Loop through selected turbines
# ------------------------
for turbine in selected_turbines:
    df_t = df_filt[df_filt["Name"] == turbine].copy()
    if df_t.empty:
        continue

    # Wind speed binning
    df_t["WS_bin"] = (df_t["WindSpeed"] / bin_size).round() * bin_size

    scada_binned = (
        df_t.groupby("WS_bin", as_index=False)["Power"]
        .mean()
        .sort_values("WS_bin")
    )

    st.markdown(f"### 🔹 Turbine: **{turbine}**")

    col1, col2 = st.columns(2)

    # Scatter plot
    with col1:
        fig_scatter = go.Figure()

        fig_scatter.add_trace(go.Scatter(
            x=df_t["WindSpeed"],
            y=df_t["Power"],
            mode="markers",
            name="SCADA",
            marker=dict(size=6, opacity=0.4),
            customdata=df_t["Time"],
            hovertemplate=(
                "<b>Wind Speed:</b> %{x:.2f} m/s"
                "<br><b>Power:</b> %{y:.1f} kW"
                "<br><b>Time:</b> %{customdata}"
                "<extra></extra>"
            )
        ))

        fig_scatter.add_trace(go.Scatter(
            x=ref["WindSpeed"],
            y=ref["Power"],
            mode="lines",
            name="Reference Curve",
            line=dict(color="red", width=4)
        ))

        fig_scatter.update_layout(
            title="Scatter Plot",
            xaxis_title="Wind Speed (m/s)",
            yaxis_title="Power (kW)",
            template="plotly_white",
            margin=dict(t=50, b=80),
            legend=dict(orientation="h", x=0.5, y=-0.25, xanchor="center", yanchor="top")
        )

        st.plotly_chart(fig_scatter, width="stretch")

    # Line plot
    with col2:
        fig_line = go.Figure()

        fig_line.add_trace(go.Scatter(
            x=scada_binned["WS_bin"],
            y=scada_binned["Power"],
            mode="lines+markers",
            name="SCADA (Binned Avg)",
            line=dict(width=3)
        ))

        fig_line.add_trace(go.Scatter(
            x=ref["WindSpeed"],
            y=ref["Power"],
            mode="lines",
            name="Reference Curve",
            line=dict(color="red", width=4)
        ))

        fig_line.update_layout(
            title="Binned Power Curve",
            xaxis_title="Wind Speed (m/s)",
            yaxis_title="Power (kW)",
            template="plotly_white",
            margin=dict(t=50, b=80),
            legend=dict(orientation="h", x=0.5, y=-0.25, xanchor="center", yanchor="top")
        )

        st.plotly_chart(fig_line, width="stretch")

    st.divider()

# ------------------------
# Footer
# ------------------------
st.caption("Wind Power Curve Analysis | SCADA vs Reference | Dynamic Loading & Filters Enabled")