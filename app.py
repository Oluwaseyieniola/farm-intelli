
import os
import sqlite3
from datetime import date, datetime

import pandas as pd
import streamlit as st

# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Chain Cooperation | Agricultural Intelligence",
    page_icon="🌱",
    layout="wide"
)

DB_PATH = os.getenv("DB_PATH", "chain_ai.db")


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def get_db():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS farms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        emirate TEXT NOT NULL,
        location TEXT,
        area_m2 REAL,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS units (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        farm_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        growing_system TEXT,
        growing_medium TEXT,
        area_m2 REAL
    );

    CREATE TABLE IF NOT EXISTS crop_cycles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        unit_id INTEGER NOT NULL,
        crop TEXT NOT NULL,
        variety TEXT,
        planting_date TEXT,
        status TEXT DEFAULT 'active'
    );

    CREATE TABLE IF NOT EXISTS observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        unit_id INTEGER NOT NULL,
        crop_cycle_id INTEGER,
        domain TEXT NOT NULL,
        parameter TEXT NOT NULL,
        value REAL NOT NULL,
        unit TEXT NOT NULL,
        observed_at TEXT NOT NULL,
        source_type TEXT NOT NULL,
        source_name TEXT,
        validation_status TEXT DEFAULT 'pending',
        notes TEXT
    );

    CREATE TABLE IF NOT EXISTS harvests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        crop_cycle_id INTEGER NOT NULL,
        batch_code TEXT UNIQUE NOT NULL,
        harvest_date TEXT NOT NULL,
        harvested_kg REAL NOT NULL,
        marketable_kg REAL,
        rejected_kg REAL,
        grade TEXT
    );
    """)
    conn.commit()
    conn.close()


init_db()


# --------------------------------------------------
# DATA ACCESS
# --------------------------------------------------

def query(sql, params=()):
    conn = get_db()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def execute(sql, params=()):
    conn = get_db()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def get_farms():
    return query("SELECT * FROM farms ORDER BY id DESC")


def get_units():
    return query("""
        SELECT units.*, farms.name AS farm_name
        FROM units
        JOIN farms ON farms.id = units.farm_id
        ORDER BY units.id DESC
    """)


def get_cycles():
    return query("""
        SELECT crop_cycles.*, units.name AS unit_name,
               farms.name AS farm_name
        FROM crop_cycles
        JOIN units ON units.id = crop_cycles.unit_id
        JOIN farms ON farms.id = units.farm_id
        ORDER BY crop_cycles.id DESC
    """)


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

st.sidebar.title("🌱 Chain Cooperation")
st.sidebar.caption("Agricultural Intelligence Engine")

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Farm Registry",
        "Greenhouse Management",
        "Crop Cycles",
        "Data Collection",
        "Harvest Records",
        "Analytics & Reports"
    ]
)

st.sidebar.divider()
st.sidebar.caption("UAE Greenhouse MVP · Version 0.1")


# --------------------------------------------------
# OVERVIEW
# --------------------------------------------------

if page == "Overview":

    st.title("Agricultural Intelligence Dashboard")
    st.caption(
        "Monitor greenhouse operations, "
        "agricultural measurements and production performance."
    )

    farms = get_farms()
    units = get_units()
    cycles = get_cycles()

    observations = query("SELECT * FROM observations")
    harvests = query("SELECT * FROM harvests")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Registered farms", len(farms))
    col2.metric("Greenhouse units", len(units))
    col3.metric("Active crop cycles",
                len(cycles[cycles.status == "active"])
                if not cycles.empty else 0)
    col4.metric("Harvest batches", len(harvests))

    st.divider()

    if farms.empty:
        st.info(
            "No farm has been registered yet. "
            "Start by adding a farm in Farm Registry."
        )

    if not observations.empty:

        st.subheader("Recent agricultural observations")

        recent = observations.sort_values(
            "observed_at", ascending=False
        ).head(10)

        st.dataframe(recent, use_container_width=True)

        st.subheader("Measurement coverage")

        coverage = observations.groupby("domain").size()

        st.bar_chart(coverage)

    if not harvests.empty:

        st.subheader("Harvest performance")

        st.metric(
            "Total harvested",
            f"{harvests.harvested_kg.sum():,.2f} kg"
        )


# --------------------------------------------------
# FARM REGISTRY
# --------------------------------------------------

elif page == "Farm Registry":

    st.title("Farm Registry")
    st.caption("Register the agricultural production site.")

    with st.form("farm_form"):

        name = st.text_input("Farm name")

        emirate = st.selectbox(
            "Emirate",
            [
                "Abu Dhabi",
                "Dubai",
                "Sharjah",
                "Ajman",
                "Umm Al Quwain",
                "Ras Al Khaimah",
                "Fujairah"
            ]
        )

        location = st.text_input(
            "Location / address description"
        )

        area = st.number_input(
            "Total farm area (m²)",
            min_value=0.0
        )

        submitted = st.form_submit_button(
            "Register farm"
        )

        if submitted:

            if not name.strip():
                st.error("Farm name is required.")

            else:

                execute("""
                    INSERT INTO farms
                    (name, emirate, location, area_m2, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    name,
                    emirate,
                    location,
                    area,
                    datetime.now().isoformat()
                ))

                st.success("Farm registered successfully.")
                st.rerun()

    st.divider()
    st.subheader("Registered farms")

    farms = get_farms()
    st.dataframe(farms, use_container_width=True)


# --------------------------------------------------
# GREENHOUSE MANAGEMENT
# --------------------------------------------------

elif page == "Greenhouse Management":

    st.title("Greenhouse Management")

    farms = get_farms()

    if farms.empty:
        st.warning("Register a farm first.")

    else:

        farm_map = dict(
            zip(farms.name, farms.id)
        )

        with st.form("unit_form"):

            farm_name = st.selectbox(
                "Select farm",
                list(farm_map.keys())
            )

            unit_name = st.text_input(
                "Greenhouse / production unit name"
            )

            system = st.selectbox(
                "Growing system",
                [
                    "Hydroponic",
                    "Soil-based",
                    "Coco coir",
                    "Rockwool",
                    "Mixed",
                    "Other"
                ]
            )

            medium = st.text_input(
                "Growing medium details"
            )

            area = st.number_input(
                "Production area (m²)",
                min_value=0.0
            )

            submitted = st.form_submit_button(
                "Register greenhouse"
            )

            if submitted:

                if not unit_name.strip():
                    st.error("Greenhouse name is required.")

                else:

                    execute("""
                        INSERT INTO units
                        (farm_id, name, growing_system,
                         growing_medium, area_m2)
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        farm_map[farm_name],
                        unit_name,
                        system,
                        medium,
                        area
                    ))

                    st.success("Greenhouse registered.")
                    st.rerun()

        st.divider()
        st.subheader("Production units")

        st.dataframe(
            get_units(),
            use_container_width=True
        )


# --------------------------------------------------
# CROP CYCLES
# --------------------------------------------------

elif page == "Crop Cycles":

    st.title("Crop Cycle Management")

    units = get_units()

    if units.empty:
        st.warning("Register a greenhouse first.")

    else:

        unit_map = dict(
            zip(units.name, units.id)
        )

        with st.form("crop_form"):

            unit_name = st.selectbox(
                "Production unit",
                list(unit_map.keys())
            )

            crop = st.selectbox(
                "Crop",
                [
                    "Tomato",
                    "Cucumber",
                    "Lettuce",
                    "Strawberry",
                    "Pepper",
                    "Other"
                ]
            )

            variety = st.text_input("Crop variety")

            planting = st.date_input(
                "Planting date",
                value=date.today()
            )

            submitted = st.form_submit_button(
                "Create crop cycle"
            )

            if submitted:

                execute("""
                    INSERT INTO crop_cycles
                    (unit_id, crop, variety, planting_date)
                    VALUES (?, ?, ?, ?)
                """, (
                    unit_map[unit_name],
                    crop,
                    variety,
                    planting.isoformat()
                ))

                st.success("Crop cycle created.")
                st.rerun()

    st.divider()

    st.dataframe(
        get_cycles(),
        use_container_width=True
    )


# --------------------------------------------------
# DATA COLLECTION
# --------------------------------------------------

elif page == "Data Collection":

    st.title("Agricultural Data Collection")

    units = get_units()
    cycles = get_cycles()

    if units.empty:
        st.warning("Register a greenhouse first.")

    else:

        unit_map = dict(zip(units.name, units.id))

        domains = {
            "Water": {
                "pH": "pH",
                "Electrical conductivity": "mS/cm",
                "Water salinity": "mg/L",
                "Water consumption": "m3"
            },
            "Growing medium": {
                "pH": "pH",
                "Electrical conductivity": "mS/cm",
                "Moisture": "%",
                "Nitrogen": "mg/kg",
                "Phosphorus": "mg/kg",
                "Potassium": "mg/kg"
            },
            "Environment": {
                "Temperature": "°C",
                "Relative humidity": "%",
                "CO2": "ppm",
                "Light intensity": "lux"
            },
            "Crop": {
                "Plant height": "cm",
                "Leaf condition score": "score_1_5",
                "Growth stage": "stage_code",
                "Pest incidence": "%"
            },
            "Operations": {
                "Irrigation volume": "m3",
                "Energy consumption": "kWh",
                "Labour hours": "hours"
            }
        }

        with st.form("observation_form"):

            unit_name = st.selectbox(
                "Greenhouse",
                list(unit_map.keys())
            )

            domain = st.selectbox(
                "Data domain",
                list(domains.keys())
            )

            parameter = st.selectbox(
                "Parameter",
                list(domains[domain].keys())
            )

            value = st.number_input(
                "Measured value",
                value=0.0,
                format="%.4f"
            )

            unit = domains[domain][parameter]

            observed = st.date_input(
                "Observation date",
                value=date.today()
            )

            source = st.selectbox(
                "Data source",
                [
                    "Farmer reported",
                    "Manual measurement",
                    "IoT sensor",
                    "Laboratory",
                    "External system"
                ]
            )

            source_name = st.text_input(
                "Device, operator or laboratory reference"
            )

            validation = st.selectbox(
                "Validation status",
                ["pending", "verified", "rejected"]
            )

            notes = st.text_area("Additional notes")

            submitted = st.form_submit_button(
                "Save observation"
            )

            if submitted:

                execute("""
                    INSERT INTO observations
                    (unit_id, domain, parameter, value,
                     unit, observed_at, source_type,
                     source_name, validation_status, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    unit_map[unit_name],
                    domain,
                    parameter,
                    value,
                    unit,
                    observed.isoformat(),
                    source,
                    source_name,
                    validation,
                    notes
                ))

                st.success("Observation saved.")
                st.rerun()

    st.divider()
    st.subheader("Observation history")

    obs = query("SELECT * FROM observations ORDER BY id DESC")

    st.dataframe(obs, use_container_width=True)


# --------------------------------------------------
# HARVEST RECORDS
# --------------------------------------------------

elif page == "Harvest Records":

    st.title("Harvest & Food Batch Records")

    cycles = get_cycles()

    if cycles.empty:
        st.warning("Create a crop cycle first.")

    else:

        cycle_labels = {
            f"{r.crop} | {r.unit_name} | Cycle {r.id}": r.id
            for r in cycles.itertuples()
        }

        with st.form("harvest_form"):

            cycle_label = st.selectbox(
                "Crop cycle",
                list(cycle_labels.keys())
            )

            batch = st.text_input(
                "Unique batch code"
            )

            harvest_date = st.date_input(
                "Harvest date",
                value=date.today()
            )

            total = st.number_input(
                "Total harvested (kg)",
                min_value=0.0
            )

            marketable = st.number_input(
                "Marketable quantity (kg)",
                min_value=0.0
            )

            rejected = st.number_input(
                "Rejected quantity (kg)",
                min_value=0.0
            )

            grade = st.selectbox(
                "Produce grade",
                ["Unclassified", "Grade A", "Grade B", "Grade C"]
            )

            submitted = st.form_submit_button(
                "Save harvest batch"
            )

            if submitted:

                if not batch.strip():
                    st.error("Batch code is required.")

                elif marketable + rejected > total:
                    st.error(
                        "Marketable and rejected quantities "
                        "cannot exceed total harvested quantity."
                    )

                else:

                    try:

                        execute("""
                            INSERT INTO harvests
                            (crop_cycle_id, batch_code, harvest_date,
                             harvested_kg, marketable_kg,
                             rejected_kg, grade)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        """, (
                            cycle_labels[cycle_label],
                            batch,
                            harvest_date.isoformat(),
                            total,
                            marketable,
                            rejected,
                            grade
                        ))

                        st.success("Harvest batch recorded.")
                        st.rerun()

                    except sqlite3.IntegrityError:
                        st.error("This batch code already exists.")

    st.divider()

    st.subheader("Harvest history")

    harvests = query("SELECT * FROM harvests")

    st.dataframe(harvests, use_container_width=True)


# --------------------------------------------------
# ANALYTICS
# --------------------------------------------------

elif page == "Analytics & Reports":

    st.title("Agricultural Intelligence & Analytics")

    observations = query("""
        SELECT observations.*, units.area_m2
        FROM observations
        JOIN units ON units.id = observations.unit_id
    """)

    harvests = query("""
        SELECT harvests.*, units.area_m2
        FROM harvests
        JOIN crop_cycles ON crop_cycles.id =
            harvests.crop_cycle_id
        JOIN units ON units.id = crop_cycles.unit_id
    """)

    if harvests.empty:

        st.info(
            "Harvest records are required to calculate "
            "production performance."
        )

    else:

        total = harvests.harvested_kg.sum()
        marketable = harvests.marketable_kg.sum()
        rejected = harvests.rejected_kg.sum()

        area = harvests.area_m2.dropna()

        c1, c2, c3 = st.columns(3)

        c1.metric("Total harvest", f"{total:,.2f} kg")

        c2.metric(
            "Marketable yield",
            f"{(marketable / total * 100):.2f}%"
            if total > 0 else "N/A"
        )

        c3.metric(
            "Rejected produce",
            f"{(rejected / total * 100):.2f}%"
            if total > 0 else "N/A"
        )

        if not area.empty and area.sum() > 0:

            c4, c5 = st.columns(2)

            c4.metric(
                "Yield per area",
                f"{total / area.sum():.3f} kg/m²"
            )

        water = observations[
            observations.parameter == "Water consumption"
        ] if not observations.empty else pd.DataFrame()

        if not water.empty:

            water_total = water.value.sum()

            st.metric(
                "Recorded water consumption",
                f"{water_total:,.3f} m³"
            )

            if water_total > 0:

                st.metric(
                    "Water productivity",
                    f"{total / water_total:.3f} kg/m³"
                )

        st.divider()

        st.subheader("Harvest history")

        st.bar_chart(
            harvests.set_index("harvest_date")[
                ["harvested_kg", "marketable_kg", "rejected_kg"]
            ]
        )

    st.divider()

    st.subheader("Export farm data")

    for table in [
        "farms",
        "units",
        "crop_cycles",
        "observations",
        "harvests"
    ]:

        df = query(f"SELECT * FROM {table}")

        st.download_button(
            f"Download {table}.csv",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"{table}.csv",
            mime="text/csv",
            key=f"download_{table}"
        )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Chain Cooperation | Agricultural Intelligence Engine | "
    "Prototype 0.1. All timestamps and observations are "
    "prototype records. Verify source data before operational use."
)
