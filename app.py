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
    layout="wide",
)

DB_PATH = os.getenv("DB_PATH", "chain_ai.db")

VALID_DOMAINS = {
    "Water": {
        "pH": "pH",
        "Electrical conductivity": "mS/cm",
        "Water salinity": "mg/L",
        "Water consumption": "m3",
    },
    "Growing medium": {
        "pH": "pH",
        "Electrical conductivity": "mS/cm",
        "Moisture": "%",
        "Nitrogen": "mg/kg",
        "Phosphorus": "mg/kg",
        "Potassium": "mg/kg",
    },
    "Environment": {
        "Temperature": "°C",
        "Relative humidity": "%",
        "CO2": "ppm",
        "Light intensity": "lux",
    },
    "Crop": {
        "Plant height": "cm",
        "Leaf condition score": "score_1_5",
        "Growth stage": "stage_code",
        "Pest incidence": "%",
    },
    "Operations": {
        "Irrigation volume": "m3",
        "Energy consumption": "kWh",
        "Labour hours": "hours",
    },
}

VALID_SOURCES = {
    "Farmer reported",
    "Manual measurement",
    "IoT sensor",
    "Laboratory",
    "External system",
}

VALID_STATUSES = {"pending", "verified", "rejected"}

# Baseline nutritional values per 100g of edible produce
NUTRITION_PER_100G = {
    "Tomato": {
        "Calories (kcal)": 18.0,
        "Protein (g)": 0.9,
        "Carbohydrates (g)": 3.9,
        "Fiber (g)": 1.2,
        "Vitamin C (mg)": 13.7,
        "Potassium (mg)": 237.0,
        "Vitamin A (mcg)": 42.0,
    },
    "Cucumber": {
        "Calories (kcal)": 15.0,
        "Protein (g)": 0.7,
        "Carbohydrates (g)": 3.6,
        "Fiber (g)": 0.5,
        "Vitamin C (mg)": 2.8,
        "Potassium (mg)": 147.0,
        "Vitamin A (mcg)": 5.0,
    },
    "Lettuce": {
        "Calories (kcal)": 15.0,
        "Protein (g)": 1.4,
        "Carbohydrates (g)": 2.9,
        "Fiber (g)": 1.3,
        "Vitamin C (mg)": 9.2,
        "Potassium (mg)": 194.0,
        "Vitamin A (mcg)": 370.0,
    },
    "Strawberry": {
        "Calories (kcal)": 32.0,
        "Protein (g)": 0.7,
        "Carbohydrates (g)": 7.7,
        "Fiber (g)": 2.0,
        "Vitamin C (mg)": 58.8,
        "Potassium (mg)": 153.0,
        "Vitamin A (mcg)": 1.0,
    },
    "Pepper": {
        "Calories (kcal)": 26.0,
        "Protein (g)": 1.0,
        "Carbohydrates (g)": 6.0,
        "Fiber (g)": 1.7,
        "Vitamin C (mg)": 127.7,
        "Potassium (mg)": 211.0,
        "Vitamin A (mcg)": 157.0,
    },
    "Other": {
        "Calories (kcal)": 25.0,
        "Protein (g)": 1.0,
        "Carbohydrates (g)": 5.0,
        "Fiber (g)": 1.5,
        "Vitamin C (mg)": 15.0,
        "Potassium (mg)": 180.0,
        "Vitamin A (mcg)": 40.0,
    },
}

# Farm-level precision nutrition multipliers based on production system
SYSTEM_NUTRITION_FACTORS = {
    "Hydroponic": {
        "Vitamin C (mg)": 1.05,
        "Potassium (mg)": 1.04,
        "Fiber (g)": 0.96,
        "note": "Controlled nutrient solution supports steady mineral & antioxidant uptake.",
    },
    "Coco coir": {
        "Vitamin C (mg)": 1.04,
        "Potassium (mg)": 1.03,
        "Fiber (g)": 0.98,
        "note": "Balanced aeration and root-zone moisture support consistent micronutrient delivery.",
    },
    "Rockwool": {
        "Vitamin C (mg)": 1.03,
        "Potassium (mg)": 1.03,
        "Fiber (g)": 0.97,
        "note": "High water-holding uniformity aids targeted fertigation.",
    },
    "Soil-based": {
        "Fiber (g)": 1.05,
        "Potassium (mg)": 1.02,
        "Vitamin A (mcg)": 1.03,
        "note": "Complex soil microbiome and organic matter can increase structural fiber & carotenoids.",
    },
    "Mixed": {
        "Vitamin C (mg)": 1.02,
        "Potassium (mg)": 1.02,
        "note": "Hybrid production setup across units.",
    },
    "Other": {
        "note": "Standard baseline reference applied.",
    },
}


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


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
        area_m2 REAL,
        FOREIGN KEY (farm_id) REFERENCES farms(id)
    );

    CREATE TABLE IF NOT EXISTS crop_cycles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        unit_id INTEGER NOT NULL,
        crop TEXT NOT NULL,
        variety TEXT,
        planting_date TEXT,
        status TEXT DEFAULT 'active',
        FOREIGN KEY (unit_id) REFERENCES units(id)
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
        notes TEXT,
        FOREIGN KEY (unit_id) REFERENCES units(id),
        FOREIGN KEY (crop_cycle_id) REFERENCES crop_cycles(id)
    );

    CREATE TABLE IF NOT EXISTS harvests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        crop_cycle_id INTEGER NOT NULL,
        batch_code TEXT UNIQUE NOT NULL,
        harvest_date TEXT NOT NULL,
        harvested_kg REAL NOT NULL,
        marketable_kg REAL,
        rejected_kg REAL,
        grade TEXT,
        FOREIGN KEY (crop_cycle_id) REFERENCES crop_cycles(id)
    );
    """)
    conn.commit()
    conn.close()


init_db()


# --------------------------------------------------
# DATA ACCESS & HELPERS
# --------------------------------------------------

def query(sql, params=()):
    conn = get_db()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def execute(sql, params=()):
    conn = get_db()
    try:
        with conn:
            conn.execute(sql, params)
    finally:
        conn.close()


def get_farms():
    return query("SELECT * FROM farms ORDER BY id DESC")


def get_units():
    return query("""
        SELECT units.*,
               farms.name AS farm_name,
               farms.emirate AS emirate
        FROM units
        JOIN farms ON farms.id = units.farm_id
        ORDER BY units.id DESC
    """)


def get_cycles():
    return query("""
        SELECT crop_cycles.id,
               crop_cycles.unit_id,
               crop_cycles.crop,
               crop_cycles.variety,
               crop_cycles.planting_date,
               crop_cycles.status,
               units.name AS unit_name,
               units.growing_system,
               units.growing_medium,
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name,
               farms.emirate AS emirate
        FROM crop_cycles
        JOIN units ON units.id = crop_cycles.unit_id
        JOIN farms ON farms.id = units.farm_id
        ORDER BY crop_cycles.id DESC
    """)


def build_observation_csv_template() -> bytes:
    sample = pd.DataFrame(
        [
            {
                "unit_id": 1,
                "unit_name": "",
                "crop_cycle_id": "",
                "domain": "Water",
                "parameter": "pH",
                "value": 6.2,
                "unit": "pH",
                "observed_at": date.today().isoformat(),
                "source_type": "IoT sensor",
                "source_name": "Sensor-Node-01",
                "validation_status": "verified",
                "notes": "Morning nutrient tank check",
            },
            {
                "unit_id": "",
                "unit_name": "Greenhouse A",
                "crop_cycle_id": "",
                "domain": "Environment",
                "parameter": "Temperature",
                "value": 27.5,
                "unit": "°C",
                "observed_at": date.today().isoformat(),
                "source_type": "Laboratory",
                "source_name": "Lab-Ref-104",
                "validation_status": "pending",
                "notes": "",
            },
        ]
    )
    return sample.to_csv(index=False).encode("utf-8")


def insert_observations_bulk(rows: list[tuple]) -> int:
    sql = """
        INSERT INTO observations (
            unit_id, crop_cycle_id, domain, parameter, value,
            unit, observed_at, source_type, source_name,
            validation_status, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    conn = get_db()
    try:
        with conn:
            conn.executemany(sql, rows)
        return len(rows)
    finally:
        conn.close()


def analyze_food_with_farm_details(
    food: str,
    farm_name: str,
    emirate: str,
    unit_name: str,
    growing_system: str,
    growing_medium: str,
    unit_area_m2: float | None,
    quantity_kg: float = 1.0,
) -> dict:
    """Inspect farm & greenhouse details for a food and return adjusted nutrition."""
    base = NUTRITION_PER_100G.get(food, NUTRITION_PER_100G["Other"]).copy()
    sys_cfg = SYSTEM_NUTRITION_FACTORS.get(
        growing_system or "Other", SYSTEM_NUTRITION_FACTORS["Other"]
    )

    adjusted_100g = base.copy()
    applied_adjustments = []

    for nutrient, factor in sys_cfg.items():
        if nutrient == "note":
            continue
        if nutrient in adjusted_100g:
            old_val = adjusted_100g[nutrient]
            new_val = round(old_val * factor, 2)
            adjusted_100g[nutrient] = new_val
            pct_change = round((factor - 1.0) * 100, 1)
            sign = "+" if pct_change >= 0 else ""
            applied_adjustments.append(f"{nutrient}: {sign}{pct_change}% ({growing_system})")

    medium_text = (growing_medium or "").lower()
    if any(k in medium_text for k in ["compost", "organic", "humic", "biochar"]):
        for k in ["Fiber (g)", "Vitamin C (mg)", "Potassium (mg)"]:
            if k in adjusted_100g:
                adjusted_100g[k] = round(adjusted_100g[k] * 1.03, 2)
        applied_adjustments.append(f"+3% on select nutrients from medium '{growing_medium}'")

    hundred_g_units = max(float(quantity_kg), 0.0) * 10.0
    total_yield = {
        nut: round(val * hundred_g_units, 2) for nut, val in adjusted_100g.items()
    }

    return {
        "food": food,
        "farm_name": farm_name,
        "emirate": emirate,
        "unit_name": unit_name,
        "growing_system": growing_system or "Unspecified",
        "growing_medium": growing_medium or "Unspecified",
        "unit_area_m2": unit_area_m2 if pd.notna(unit_area_m2) else "N/A",
        "quantity_kg": float(quantity_kg),
        "rationale": sys_cfg.get("note", ""),
        "adjustments": applied_adjustments,
        "base_100g": base,
        "adjusted_100g": adjusted_100g,
        "total_yield": total_yield,
    }


def compute_harvest_nutrition(harvests_df: pd.DataFrame) -> pd.DataFrame:
    """Attach per-100g farm-adjusted and total batch/crop nutritional yields."""
    if harvests_df.empty:
        return pd.DataFrame()

    df = harvests_df.copy()
    effective_kg = df.apply(
        lambda r: float(r["marketable_kg"])
        if pd.notna(r.get("marketable_kg")) and float(r["marketable_kg"]) > 0
        else float(r["harvested_kg"]),
        axis=1,
    )
    df["effective_kg"] = effective_kg
    hundred_g_units = df["effective_kg"] * 10.0

    nutrients = list(next(iter(NUTRITION_PER_100G.values())).keys())
    for nut in nutrients:
        per_100g_col = f"{nut} / 100g"
        total_col = f"Total {nut}"

        def _adj_val(row):
            base_val = NUTRITION_PER_100G.get(row["crop"], NUTRITION_PER_100G["Other"])[nut]
            sys_cfg = SYSTEM_NUTRITION_FACTORS.get(
                row.get("growing_system") or "Other", SYSTEM_NUTRITION_FACTORS["Other"]
            )
            factor = sys_cfg.get(nut, 1.0)
            val = base_val * factor
            medium_text = str(row.get("growing_medium") or "").lower()
            if any(k in medium_text for k in ["compost", "organic", "humic", "biochar"]) and nut in [
                "Fiber (g)",
                "Vitamin C (mg)",
                "Potassium (mg)",
            ]:
                val *= 1.03
            return round(val, 2)

        df[per_100g_col] = df.apply(_adj_val, axis=1)
        df[total_col] = (df[per_100g_col] * hundred_g_units).round(2)

    return df


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

st.sidebar.title("🌱 Chain Cooperation")
st.sidebar.caption("Agricultural & Precision Nutrition Engine")

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Farm Registry",
        "Greenhouse Management",
        "Crop Cycles",
        "Data Collection",
        "Harvest Records",
        "Analytics & Reports",
    ],
)

st.sidebar.divider()
st.sidebar.caption("UAE Greenhouse MVP · Version 0.3")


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
    col3.metric(
        "Active crop cycles",
        len(cycles[cycles.status == "active"]) if not cycles.empty else 0,
    )
    col4.metric("Harvest batches", len(harvests))

    st.divider()

    if farms.empty:
        st.info(
            "No farm has been registered yet. "
            "Start by adding a farm in Farm Registry."
        )

    if not observations.empty:
        st.subheader("Recent agricultural observations")
        recent = observations.sort_values("observed_at", ascending=False).head(10)
        st.dataframe(recent, use_container_width=True)

        st.subheader("Measurement coverage")
        coverage = observations.groupby("domain").size()
        st.bar_chart(coverage)

    if not harvests.empty:
        st.subheader("Harvest performance")
        st.metric("Total harvested", f"{harvests.harvested_kg.sum():,.2f} kg")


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
                "Fujairah",
            ],
        )
        location = st.text_input("Location / address description")
        area = st.number_input("Total farm area (m²)", min_value=0.0)
        submitted = st.form_submit_button("Register farm")

        if submitted:
            if not name.strip():
                st.error("Farm name is required.")
            else:
                execute(
                    """
                    INSERT INTO farms
                    (name, emirate, location, area_m2, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        name.strip(),
                        emirate,
                        location.strip(),
                        area,
                        datetime.now().isoformat(),
                    ),
                )
                st.success("Farm registered successfully.")
                st.rerun()

    st.divider()
    st.subheader("Registered farms")
    st.dataframe(get_farms(), use_container_width=True)


# --------------------------------------------------
# GREENHOUSE MANAGEMENT
# --------------------------------------------------

elif page == "Greenhouse Management":

    st.title("Greenhouse Management")
    farms = get_farms()

    if farms.empty:
        st.warning("Register a farm first.")
    else:
        farm_labels = {
            f"{r.name} ({r.emirate}) [ID {r.id}]": r.id
            for r in farms.itertuples()
        }

        with st.form("unit_form"):
            farm_label = st.selectbox("Select farm", list(farm_labels.keys()))
            unit_name = st.text_input("Greenhouse / production unit name")
            system = st.selectbox(
                "Growing system",
                [
                    "Hydroponic",
                    "Soil-based",
                    "Coco coir",
                    "Rockwool",
                    "Mixed",
                    "Other",
                ],
            )
            medium = st.text_input("Growing medium details")
            area = st.number_input("Production area (m²)", min_value=0.0)
            submitted = st.form_submit_button("Register greenhouse")

            if submitted:
                if not unit_name.strip():
                    st.error("Greenhouse name is required.")
                else:
                    execute(
                        """
                        INSERT INTO units
                        (farm_id, name, growing_system,
                         growing_medium, area_m2)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            farm_labels[farm_label],
                            unit_name.strip(),
                            system,
                            medium.strip(),
                            area,
                        ),
                    )
                    st.success("Greenhouse registered.")
                    st.rerun()

        st.divider()
        st.subheader("Production units")
        st.dataframe(get_units(), use_container_width=True)


# --------------------------------------------------
# CROP CYCLES
# --------------------------------------------------

elif page == "Crop Cycles":

    st.title("Crop Cycle Management")
    units = get_units()

    if units.empty:
        st.warning("Register a greenhouse first.")
    else:
        unit_labels = {
            f"{r.name} — {r.farm_name} [ID {r.id}]": r.id
            for r in units.itertuples()
        }

        with st.form("crop_form"):
            unit_label = st.selectbox("Production unit", list(unit_labels.keys()))
            crop = st.selectbox(
                "Crop",
                [
                    "Tomato",
                    "Cucumber",
                    "Lettuce",
                    "Strawberry",
                    "Pepper",
                    "Other",
                ],
            )
            variety = st.text_input("Crop variety")
            planting = st.date_input("Planting date", value=date.today())
            submitted = st.form_submit_button("Create crop cycle")

            if submitted:
                execute(
                    """
                    INSERT INTO crop_cycles
                    (unit_id, crop, variety, planting_date)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        unit_labels[unit_label],
                        crop,
                        variety.strip(),
                        planting.isoformat(),
                    ),
                )
                st.success("Crop cycle created.")
                st.rerun()

    st.divider()
    st.dataframe(get_cycles(), use_container_width=True)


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
        unit_labels = {
            f"{r.name} — {r.farm_name} [ID {r.id}]": r.id
            for r in units.itertuples()
        }
        valid_unit_ids = set(units["id"].tolist())
        unit_name_to_id = {
            str(r["name"]).strip().lower(): int(r["id"])
            for _, r in units.iterrows()
        }
        valid_cycle_ids = set(cycles["id"].tolist()) if not cycles.empty else set()

        with st.expander("Bulk CSV Import (Sensor & Lab Observations)", expanded=False):
            st.caption(
                "Upload a CSV file with columns: domain, parameter, value, observed_at, "
                "source_type, and either unit_id or unit_name. Optional columns: "
                "crop_cycle_id, unit, source_name, validation_status, notes."
            )

            st.download_button(
                "Download CSV Template",
                data=build_observation_csv_template(),
                file_name="observations_template.csv",
                mime="text/csv",
                key="download_obs_template",
            )

            uploaded_file = st.file_uploader(
                "Choose observations CSV",
                type=["csv"],
                key="obs_csv_uploader",
            )

            if uploaded_file is not None:
                try:
                    raw_df = pd.read_csv(uploaded_file)
                except Exception as exc:
                    st.error(f"Could not read CSV file: {exc}")
                    raw_df = None

                if raw_df is not None and raw_df.empty:
                    st.warning("The uploaded CSV contains no data rows.")
                elif raw_df is not None:
                    raw_df.columns = [str(c).strip() for c in raw_df.columns]
                    st.markdown("**Uploaded Data Preview**")
                    st.dataframe(raw_df.head(20), use_container_width=True)

                    valid_rows = []
                    errors = []

                    for idx, r in raw_df.iterrows():
                        row_num = idx + 2
                        resolved_unit_id = None

                        if (
                            "unit_id" in raw_df.columns
                            and pd.notna(r.get("unit_id"))
                            and str(r.get("unit_id")).strip() != ""
                        ):
                            try:
                                uid_val = int(float(r["unit_id"]))
                                if uid_val in valid_unit_ids:
                                    resolved_unit_id = uid_val
                                else:
                                    errors.append(f"Row {row_num}: unit_id {uid_val} does not exist.")
                            except ValueError:
                                errors.append(f"Row {row_num}: invalid unit_id '{r['unit_id']}'.")
                        elif (
                            "unit_name" in raw_df.columns
                            and pd.notna(r.get("unit_name"))
                            and str(r.get("unit_name")).strip() != ""
                        ):
                            uname_key = str(r["unit_name"]).strip().lower()
                            if uname_key in unit_name_to_id:
                                resolved_unit_id = unit_name_to_id[uname_key]
                            else:
                                errors.append(f"Row {row_num}: unit_name '{r['unit_name']}' not found.")
                        else:
                            errors.append(f"Row {row_num}: missing unit_id or unit_name.")

                        resolved_cycle_id = None
                        if (
                            "crop_cycle_id" in raw_df.columns
                            and pd.notna(r.get("crop_cycle_id"))
                            and str(r.get("crop_cycle_id")).strip() != ""
                        ):
                            try:
                                cid_val = int(float(r["crop_cycle_id"]))
                                if cid_val in valid_cycle_ids:
                                    resolved_cycle_id = cid_val
                                else:
                                    errors.append(f"Row {row_num}: crop_cycle_id {cid_val} does not exist.")
                            except ValueError:
                                errors.append(f"Row {row_num}: invalid crop_cycle_id '{r['crop_cycle_id']}'.")

                        domain_val = str(r.get("domain", "")).strip()
                        param_val = str(r.get("parameter", "")).strip()
                        if domain_val not in VALID_DOMAINS:
                            errors.append(
                                f"Row {row_num}: invalid domain '{domain_val}'. "
                                f"Expected one of {sorted(VALID_DOMAINS.keys())}."
                            )
                            continue
                        if param_val not in VALID_DOMAINS[domain_val]:
                            errors.append(
                                f"Row {row_num}: invalid parameter '{param_val}' for domain '{domain_val}'."
                            )
                            continue

                        try:
                            num_val = float(r.get("value"))
                            if pd.isna(num_val):
                                raise ValueError("NaN")
                        except (TypeError, ValueError):
                            errors.append(f"Row {row_num}: invalid numeric value '{r.get('value')}'.")
                            continue

                        raw_unit = r.get("unit")
                        if pd.notna(raw_unit) and str(raw_unit).strip() != "":
                            meas_unit = str(raw_unit).strip()
                        else:
                            meas_unit = VALID_DOMAINS[domain_val][param_val]

                        raw_obs_date = str(r.get("observed_at", "")).strip()
                        parsed_dt = pd.to_datetime(raw_obs_date, errors="coerce")
                        if pd.isna(parsed_dt):
                            errors.append(f"Row {row_num}: invalid observed_at date '{raw_obs_date}'.")
                            continue
                        obs_date_str = parsed_dt.date().isoformat()

                        source_val = str(r.get("source_type", "")).strip()
                        if source_val not in VALID_SOURCES:
                            errors.append(
                                f"Row {row_num}: invalid source_type '{source_val}'. "
                                f"Expected one of {sorted(VALID_SOURCES)}."
                            )
                            continue

                        source_name_val = (
                            str(r.get("source_name")).strip()
                            if "source_name" in raw_df.columns and pd.notna(r.get("source_name"))
                            else ""
                        )

                        status_val = (
                            str(r.get("validation_status")).strip().lower()
                            if "validation_status" in raw_df.columns
                            and pd.notna(r.get("validation_status"))
                            and str(r.get("validation_status")).strip() != ""
                            else "pending"
                        )
                        if status_val not in VALID_STATUSES:
                            errors.append(
                                f"Row {row_num}: invalid validation_status '{status_val}'."
                            )
                            continue

                        notes_val = (
                            str(r.get("notes")).strip()
                            if "notes" in raw_df.columns and pd.notna(r.get("notes"))
                            else ""
                        )

                        if resolved_unit_id is not None:
                            valid_rows.append(
                                (
                                    resolved_unit_id,
                                    resolved_cycle_id,
                                    domain_val,
                                    param_val,
                                    num_val,
                                    meas_unit,
                                    obs_date_str,
                                    source_val,
                                    source_name_val,
                                    status_val,
                                    notes_val,
                                )
                            )

                    if errors:
                        st.error(f"Found {len(errors)} validation issue(s):")
                        for err in errors[:15]:
                            st.write(f"- {err}")
                        if len(errors) > 15:
                            st.caption(f"...and {len(errors) - 15} more errors.")

                    if valid_rows and not errors:
                        st.success(f"{len(valid_rows)} row(s) validated and ready to import.")
                        if st.button(
                            f"Import {len(valid_rows)} observations into SQLite",
                            type="primary",
                            key="confirm_bulk_import",
                        ):
                            try:
                                inserted_count = insert_observations_bulk(valid_rows)
                                st.success(
                                    f"Successfully imported {inserted_count} observation(s)."
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Database import failed: {exc}")
                    elif valid_rows and errors:
                        st.info(
                            f"{len(valid_rows)} rows look valid, but import is blocked until "
                            "all validation errors above are resolved."
                        )

        st.divider()

        selected_unit_label = st.selectbox(
            "Greenhouse",
            list(unit_labels.keys()),
            key="single_obs_unit",
        )
        selected_unit_id = unit_labels[selected_unit_label]

        domain = st.selectbox(
            "Data domain",
            list(VALID_DOMAINS.keys()),
            key="single_obs_domain",
        )

        parameter = st.selectbox(
            "Parameter",
            list(VALID_DOMAINS[domain].keys()),
            key="single_obs_param",
        )

        unit_cycles = (
            cycles[cycles["unit_id"] == selected_unit_id]
            if not cycles.empty
            else pd.DataFrame()
        )
        cycle_options = {"None / General": None}
        if not unit_cycles.empty:
            for r in unit_cycles.itertuples():
                cycle_options[f"Cycle {r.id}: {r.crop} ({r.status})"] = int(r.id)

        with st.form("observation_form"):
            selected_cycle_label = st.selectbox(
                "Crop cycle (optional)",
                list(cycle_options.keys()),
            )
            value = st.number_input("Measured value", value=0.0, format="%.4f")
            meas_unit = VALID_DOMAINS[domain][parameter]
            observed = st.date_input("Observation date", value=date.today())
            source = st.selectbox("Data source", sorted(VALID_SOURCES))
            source_name = st.text_input("Device, operator or laboratory reference")
            validation = st.selectbox(
                "Validation status",
                ["pending", "verified", "rejected"],
            )
            notes = st.text_area("Additional notes")
            submitted = st.form_submit_button("Save observation")

            if submitted:
                insert_observations_bulk(
                    [
                        (
                            selected_unit_id,
                            cycle_options[selected_cycle_label],
                            domain,
                            parameter,
                            float(value),
                            meas_unit,
                            observed.isoformat(),
                            source,
                            source_name.strip(),
                            validation,
                            notes.strip(),
                        )
                    ]
                )
                st.success("Observation saved.")
                st.rerun()

    st.divider()
    st.subheader("Observation history")
    st.dataframe(
        query("SELECT * FROM observations ORDER BY id DESC"),
        use_container_width=True,
    )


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
            cycle_label = st.selectbox("Crop cycle", list(cycle_labels.keys()))
            batch = st.text_input("Unique batch code")
            harvest_date = st.date_input("Harvest date", value=date.today())
            total = st.number_input("Total harvested (kg)", min_value=0.0)
            marketable = st.number_input("Marketable quantity (kg)", min_value=0.0)
            rejected = st.number_input("Rejected quantity (kg)", min_value=0.0)
            grade = st.selectbox(
                "Produce grade",
                ["Unclassified", "Grade A", "Grade B", "Grade C"],
            )
            submitted = st.form_submit_button("Save harvest batch")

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
                        execute(
                            """
                            INSERT INTO harvests
                            (crop_cycle_id, batch_code, harvest_date,
                             harvested_kg, marketable_kg,
                             rejected_kg, grade)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                cycle_labels[cycle_label],
                                batch.strip(),
                                harvest_date.isoformat(),
                                total,
                                marketable,
                                rejected,
                                grade,
                            ),
                        )
                        st.success("Harvest batch recorded.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("This batch code already exists.")

    st.divider()
    st.subheader("Harvest history")
    st.dataframe(query("SELECT * FROM harvests"), use_container_width=True)


# --------------------------------------------------
# ANALYTICS & REPORTS
# --------------------------------------------------

elif page == "Analytics & Reports":

    st.title("Agricultural & Precision Nutrition Intelligence")
    st.caption(
        "Combine farm and greenhouse details with crop nutritional profiles "
        "to visualize nutrient density and harvest nutritional output."
    )

    observations = query("""
        SELECT observations.*,
               units.name AS unit_name,
               units.growing_system AS growing_system,
               units.growing_medium AS growing_medium,
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name,
               farms.emirate AS emirate
        FROM observations
        JOIN units ON units.id = observations.unit_id
        JOIN farms ON farms.id = units.farm_id
    """)

    harvests = query("""
        SELECT harvests.*,
               crop_cycles.unit_id,
               crop_cycles.crop,
               crop_cycles.variety,
               crop_cycles.planting_date,
               crop_cycles.status,
               units.name AS unit_name,
               units.growing_system,
               units.growing_medium,
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name,
               farms.emirate AS emirate
        FROM harvests
        JOIN crop_cycles ON crop_cycles.id = harvests.crop_cycle_id
        JOIN units ON units.id = crop_cycles.unit_id
        JOIN farms ON farms.id = units.farm_id
    """)

    tab_nutrition, tab_agronomy = st.tabs(
        ["🥗 Nutritional Content Graphics", "🌿 Agronomy & Harvest Telemetry"]
    )

    with tab_nutrition:
        st.subheader("Farm-Aware Precision Nutrition Analyzer")
        st.caption(
            "Looks up the farm, emirate, greenhouse unit, growing system, and medium "
            "linked to each entered food/crop cycle before calculating nutritional content."
        )

        cycles_full = get_cycles()
        units_full = get_units()

        if cycles_full.empty:
            st.info(
                "No crop cycles found yet. Create a crop cycle in **Crop Cycles** "
                "so each food is linked to a specific farm and greenhouse unit."
            )
        else:
            harvest_totals_by_cycle = (
                harvests.groupby("crop_cycle_id")["marketable_kg"]
                .sum()
                .to_dict()
                if not harvests.empty
                else {}
            )

            entry_map = {}
            for r in cycles_full.itertuples():
                unit_row = units_full[units_full["id"] == r.unit_id]
                medium_val = (
                    unit_row.iloc[0]["growing_medium"]
                    if not unit_row.empty
                    else ""
                )
                default_kg = float(harvest_totals_by_cycle.get(r.id, 1.0) or 1.0)
                label = (
                    f"{r.crop} ({r.variety or 'Standard'}) — {r.unit_name} "
                    f"[{r.farm_name}] (Cycle #{r.id})"
                )
                entry_map[label] = {
                    "food": r.crop,
                    "farm_name": r.farm_name,
                    "emirate": r.emirate,
                    "unit_name": r.unit_name,
                    "growing_system": r.growing_system,
                    "growing_medium": medium_val,
                    "unit_area_m2": r.unit_area_m2,
                    "default_kg": default_kg,
                }

            selected_entry_label = st.selectbox(
                "Select an entered food / crop cycle",
                options=list(entry_map.keys()),
                key="farm_food_selector",
            )
            meta = entry_map[selected_entry_label]

            qty_kg = st.number_input(
                "Quantity to analyze (kg)",
                min_value=0.05,
                value=max(meta["default_kg"], 0.1),
                step=0.5,
                key="farm_food_qty_kg",
            )

            analysis = analyze_food_with_farm_details(
                food=meta["food"],
                farm_name=meta["farm_name"],
                emirate=meta["emirate"],
                unit_name=meta["unit_name"],
                growing_system=meta["growing_system"],
                growing_medium=meta["growing_medium"],
                unit_area_m2=meta["unit_area_m2"],
                quantity_kg=qty_kg,
            )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Farm & Emirate", f"{analysis['farm_name']} ({analysis['emirate']})")
            m2.metric("Greenhouse Unit", analysis["unit_name"])
            m3.metric("Growing System", analysis["growing_system"])
            m4.metric("Unit Area", f"{analysis['unit_area_m2']} m²")

            st.caption(
                f"**Growing Medium:** {analysis['growing_medium']} · "
                f"**Agronomic Note:** {analysis['rationale']}"
            )
            if analysis["adjustments"]:
                st.write(
                    "**Applied Farm Adjustments (per 100 g):** "
                    + ", ".join(analysis["adjustments"])
                )

            comp_df = pd.DataFrame(
                {
                    "Baseline (per 100g)": analysis["base_100g"],
                    "Farm-Adjusted (per 100g)": analysis["adjusted_100g"],
                }
            )

            g1, g2 = st.columns(2)
            with g1:
                st.markdown(
                    f"**{analysis['food']}: Baseline vs. Farm-Adjusted (per 100g)**"
                )
                st.bar_chart(comp_df)

            with g2:
                st.markdown(f"**Total Nutritional Content for {qty_kg:,.2f} kg**")
                total_df = pd.DataFrame.from_dict(
                    analysis["total_yield"],
                    orient="index",
                    columns=[f"Total ({qty_kg} kg)"],
                )
                st.bar_chart(total_df)

            st.dataframe(
                pd.DataFrame(
                    {
                        "Nutrient": list(analysis["base_100g"].keys()),
                        "Baseline / 100g": list(analysis["base_100g"].values()),
                        "Farm-Adjusted / 100g": list(analysis["adjusted_100g"].values()),
                        f"Total for {qty_kg:g} kg": list(analysis["total_yield"].values()),
                    }
                ).set_index("Nutrient"),
                use_container_width=True,
            )

        st.divider()
        st.subheader("Food Nutritional Profile Comparison (Per 100 g)")

        all_crops = sorted(NUTRITION_PER_100G.keys())
        selected_crops = st.multiselect(
            "Select foods / crops to compare",
            options=all_crops,
            default=["Tomato", "Lettuce", "Pepper", "Strawberry"],
        )

        if not selected_crops:
            st.info("Select at least one food/crop above to display nutritional charts.")
        else:
            profile_df = pd.DataFrame(
                {crop: NUTRITION_PER_100G[crop] for crop in selected_crops}
            ).T
            profile_df.index.name = "Food / Crop"

            col_left, col_right = st.columns([1.2, 1])
            with col_left:
                st.markdown("**Nutrient Density per 100 g by Food**")
                st.bar_chart(profile_df)

            with col_right:
                st.markdown("**Single-Nutrient Comparison Across Foods**")
                chosen_nutrient = st.selectbox(
                    "Choose nutrient",
                    options=list(profile_df.columns),
                    index=4 if "Vitamin C (mg)" in profile_df.columns else 0,
                )
                st.bar_chart(profile_df[[chosen_nutrient]])

            with st.expander("View Per-100g Nutritional Reference Table"):
                st.dataframe(profile_df, use_container_width=True)

        st.divider()
        st.subheader("Harvest Batch Nutritional Output")

        if harvests.empty:
            st.info(
                "No harvest batches recorded yet. Add a harvest in **Harvest Records** "
                "to see total nutritional output from your actual yield."
            )
        else:
            nut_harvests = compute_harvest_nutrition(harvests)
            harvest_crops = sorted(nut_harvests["crop"].unique().tolist())
            filter_crop = st.selectbox(
                "Filter harvest nutrition by food/crop",
                options=["All Crops"] + harvest_crops,
            )

            filtered_nh = (
                nut_harvests
                if filter_crop == "All Crops"
                else nut_harvests[nut_harvests["crop"] == filter_crop]
            )

            total_nut_cols = [c for c in filtered_nh.columns if c.startswith("Total ")]
            by_crop_totals = filtered_nh.groupby("crop")[total_nut_cols].sum()

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Effective Yield Used", f"{filtered_nh['effective_kg'].sum():,.2f} kg")
            k2.metric(
                "Total Calories",
                f"{filtered_nh['Total Calories (kcal)'].sum():,.0f} kcal",
            )
            k3.metric(
                "Total Protein",
                f"{filtered_nh['Total Protein (g)'].sum():,.1f} g",
            )
            k4.metric(
                "Total Vitamin C",
                f"{filtered_nh['Total Vitamin C (mg)'].sum():,.1f} mg",
            )

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Total Nutritional Yield by Crop**")
                st.bar_chart(by_crop_totals)

            with c2:
                st.markdown("**Nutritional Output Trend Over Harvest Dates**")
                trend_nutrient = st.selectbox(
                    "Select total nutrient for timeline",
                    options=total_nut_cols,
                )
                trend_df = (
                    filtered_nh.groupby("harvest_date")[trend_nutrient]
                    .sum()
                    .sort_index()
                )
                st.line_chart(trend_df)

            st.dataframe(
                filtered_nh[
                    [
                        "batch_code",
                        "harvest_date",
                        "farm_name",
                        "unit_name",
                        "growing_system",
                        "crop",
                        "effective_kg",
                    ]
                    + total_nut_cols
                ],
                use_container_width=True,
            )

    with tab_agronomy:
        if observations.empty:
            st.info("No sensor, lab, or field observations recorded yet.")
        else:
            st.subheader("Observation Trends")
            domains_avail = sorted(observations["domain"].unique().tolist())
            sel_domain = st.selectbox("Domain", domains_avail, key="ana_domain")
            dom_df = observations[observations["domain"] == sel_domain]

            params_avail = sorted(dom_df["parameter"].unique().tolist())
            sel_param = st.selectbox("Parameter", params_avail, key="ana_param")
            param_df = dom_df[dom_df["parameter"] == sel_param].copy()
            param_df["observed_dt"] = pd.to_datetime(param_df["observed_at"])
            param_df = param_df.sort_values("observed_dt")

            st.line_chart(param_df.set_index("observed_dt")["value"])

        if not harvests.empty:
            st.subheader("Harvest Quantities by Batch")
            h_chart = harvests.set_index("batch_code")[
                ["harvested_kg", "marketable_kg", "rejected_kg"]
            ].fillna(0)
            st.bar_chart(h_chart)
