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
        SELECT units.*, farms.name AS farm_name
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
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name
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
st.sidebar.caption("UAE Greenhouse MVP · Version 0.2")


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
        len(cycles[cycles.status == "active"]) if not cycles.empty else 0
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
                    name.strip(),
                    emirate,
                    location.strip(),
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

        farm_labels = {
            f"{r.name} ({r.emirate}) [ID {r.id}]": r.id
            for r in farms.itertuples()
        }

        with st.form("unit_form"):

            farm_label = st.selectbox(
                "Select farm",
                list(farm_labels.keys())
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
                        farm_labels[farm_label],
                        unit_name.strip(),
                        system,
                        medium.strip(),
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

        unit_labels = {
            f"{r.name} — {r.farm_name} [ID {r.id}]": r.id
            for r in units.itertuples()
        }

        with st.form("crop_form"):

            unit_label = st.selectbox(
                "Production unit",
                list(unit_labels.keys())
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
                    unit_labels[unit_label],
                    crop,
                    variety.strip(),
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

        # ----------------------------------------------
        # BULK CSV IMPORT
        # ----------------------------------------------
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

        # ----------------------------------------------
        # SINGLE OBSERVATION ENTRY
        # ----------------------------------------------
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

            value = st.number_input(
                "Measured value",
                value=0.0,
                format="%.4f"
            )

            meas_unit = VALID_DOMAINS[domain][parameter]

            observed = st.date_input(
                "Observation date",
                value=date.today()
            )

            source = st.selectbox(
                "Data source",
                sorted(VALID_SOURCES)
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
                            batch.strip(),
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
# ANALYTICS & REPORTS
# --------------------------------------------------

elif page == "Analytics & Reports":

    st.title("Agricultural Intelligence & Analytics")

    observations = query("""
        SELECT observations.*,
               units.name AS unit_name,
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name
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
               units.area_m2 AS unit_area_m2,
               farms.name AS farm_name
        FROM harvests
        JOIN crop_cycles ON crop_cycles.id = harvests.crop_cycle_id
        JOIN units ON units.id = crop_cycles.unit_id
        JOIN farms ON farms.id = units.farm_id
    """)

    # ----------------------------------------------
    # 1. OVERALL KPI SUMMARY
    # ----------------------------------------------
    st.subheader("Production & Resource Overview")

    if harvests.empty:
        st.info(
            "Harvest records are required to calculate cycle yield and "
            "water productivity. Add records in Harvest Records."
        )
    else:
        total_harvest = harvests["harvested_kg"].fillna(0).sum()
        total_marketable = harvests["marketable_kg"].fillna(0).sum()

        distinct_units = harvests[["unit_id", "unit_area_m2"]].drop_duplicates(
            subset=["unit_id"]
        )
        total_area = distinct_units["unit_area_m2"].dropna().sum()

        water_obs = (
            observations[observations["parameter"] == "Water consumption"].copy()
            if not observations.empty
            else pd.DataFrame()
        )
        total_water = water_obs["value"].fillna(0).sum() if not water_obs.empty else 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total harvested", f"{total_harvest:,.2f} kg")
        k2.metric(
            "Marketable share",
            f"{(total_marketable / total_harvest * 100):.1f}%"
            if total_harvest > 0 else "N/A"
        )
        k3.metric(
            "Area yield (distinct units)",
            f"{(total_harvest / total_area):.3f} kg/m²"
            if total_area > 0 else "N/A"
        )
        k4.metric(
            "Overall water productivity",
            f"{(total_harvest / total_water):.3f} kg/m³"
            if total_water > 0 else "N/A"
        )

    st.divider()

    # ----------------------------------------------
    # 2. SIDE-BY-SIDE CROP CYCLE COMPARISONS
    # ----------------------------------------------
    st.subheader("Crop Cycle Comparison: Yield & Water Productivity")

    if harvests.empty:
        st.caption("No harvest batches available for crop cycle comparison.")
    else:
        cycle_harvests = (
            harvests.groupby(
                [
                    "crop_cycle_id",
                    "unit_id",
                    "crop",
                    "variety",
                    "unit_name",
                    "farm_name",
                    "planting_date",
                    "status",
                    "unit_area_m2",
                ],
                dropna=False,
            )
            .agg(
                harvest_batches=("id", "count"),
                total_harvest_kg=("harvested_kg", "sum"),
                marketable_kg=("marketable_kg", "sum"),
                rejected_kg=("rejected_kg", "sum"),
            )
            .reset_index()
        )

        water_rows = (
            observations[observations["parameter"] == "Water consumption"].copy()
            if not observations.empty
            else pd.DataFrame(columns=["unit_id", "crop_cycle_id", "observed_at", "value"])
        )

        cycle_water_list = []
        for row in cycle_harvests.itertuples():
            if not water_rows.empty and "crop_cycle_id" in water_rows.columns:
                w_direct = water_rows[water_rows["crop_cycle_id"] == row.crop_cycle_id]
            else:
                w_direct = pd.DataFrame()

            if not w_direct.empty:
                water_m3 = w_direct["value"].fillna(0).sum()
            else:
                w_sub = water_rows[water_rows["unit_id"] == row.unit_id] if not water_rows.empty else pd.DataFrame()
                if not w_sub.empty and pd.notna(row.planting_date):
                    w_after_plant = w_sub[w_sub["observed_at"] >= str(row.planting_date)]
                    water_m3 = (
                        w_after_plant["value"].fillna(0).sum()
                        if not w_after_plant.empty
                        else w_sub["value"].fillna(0).sum()
                    )
                elif not w_sub.empty:
                    water_m3 = w_sub["value"].fillna(0).sum()
                else:
                    water_m3 = 0.0

            cycle_water_list.append(water_m3)

        cycle_harvests["water_used_m3"] = cycle_water_list
        cycle_harvests["yield_per_m2"] = cycle_harvests.apply(
            lambda r: (r["total_harvest_kg"] / r["unit_area_m2"])
            if pd.notna(r["unit_area_m2"]) and r["unit_area_m2"] > 0
            else None,
            axis=1,
        )
        cycle_harvests["water_productivity_kg_m3"] = cycle_harvests.apply(
            lambda r: (r["total_harvest_kg"] / r["water_used_m3"])
            if r["water_used_m3"] > 0
            else None,
            axis=1,
        )
        cycle_harvests["cycle_label"] = cycle_harvests.apply(
            lambda r: f"Cycle {r['crop_cycle_id']}: {r['crop']} ({r['unit_name']})",
            axis=1,
        )

        selected_cycles = st.multiselect(
            "Select crop cycles to compare",
            options=cycle_harvests["cycle_label"].tolist(),
            default=cycle_harvests["cycle_label"].tolist()[:6],
        )

        comp_df = cycle_harvests[
            cycle_harvests["cycle_label"].isin(selected_cycles)
        ].copy()

        if comp_df.empty:
            st.info("Select at least one crop cycle above to view charts.")
        else:
            left_chart, right_chart = st.columns(2)

            with left_chart:
                st.markdown("**Yield by Crop Cycle (kg)**")
                yield_chart_df = comp_df.set_index("cycle_label")[
                    ["total_harvest_kg", "marketable_kg", "rejected_kg"]
                ]
                st.bar_chart(yield_chart_df, use_container_width=True)

            with right_chart:
                st.markdown("**Water Productivity by Crop Cycle (kg/m³)**")
                wp_chart_df = (
                    comp_df.set_index("cycle_label")[["water_productivity_kg_m3"]]
                    .dropna()
                )
                if wp_chart_df.empty:
                    st.caption(
                        "No water consumption observations recorded for the "
                        "selected crop cycles."
                    )
                else:
                    st.bar_chart(wp_chart_df, use_container_width=True)

            st.markdown("**Cycle Performance Summary Table**")
            display_cols = [
                "cycle_label",
                "farm_name",
                "planting_date",
                "status",
                "harvest_batches",
                "total_harvest_kg",
                "marketable_kg",
                "rejected_kg",
                "water_used_m3",
                "yield_per_m2",
                "water_productivity_kg_m3",
            ]
            st.dataframe(
                comp_df[display_cols].round(3),
                use_container_width=True,
            )

    st.divider()

    # ----------------------------------------------
    # 3. OBSERVATION TIME-SERIES CHARTS
    # ----------------------------------------------
    st.subheader("Observation Time-Series Trends")

    if observations.empty:
        st.info(
            "No observations recorded yet. Log readings in Data Collection "
            "to view time-series trends."
        )
    else:
        obs_df = observations.copy()
        obs_df["obs_date"] = pd.to_datetime(obs_df["observed_at"], errors="coerce")
        obs_df = obs_df.dropna(subset=["obs_date"])

        f1, f2, f3 = st.columns(3)

        unit_options = ["All greenhouses"] + sorted(
            obs_df["unit_name"].dropna().unique().tolist()
        )
        sel_unit = f1.selectbox("Greenhouse unit", unit_options, key="ts_unit")

        unit_filtered = (
            obs_df if sel_unit == "All greenhouses"
            else obs_df[obs_df["unit_name"] == sel_unit]
        )

        domain_options = sorted(unit_filtered["domain"].dropna().unique().tolist())
        sel_domain = f2.selectbox("Domain", domain_options, key="ts_domain")

        domain_filtered = unit_filtered[unit_filtered["domain"] == sel_domain]
        param_options = sorted(domain_filtered["parameter"].dropna().unique().tolist())
        sel_param = f3.selectbox("Parameter", param_options, key="ts_param")

        series_df = domain_filtered[domain_filtered["parameter"] == sel_param].copy()

        if not series_df.empty:
            min_d = series_df["obs_date"].min().date()
            max_d = series_df["obs_date"].max().date()

            if min_d < max_d:
                date_range = st.date_input(
                    "Date range",
                    value=(min_d, max_d),
                    min_value=min_d,
                    max_value=max_d,
                    key="ts_dates",
                )
                if isinstance(date_range, tuple) and len(date_range) == 2:
                    start_d, end_d = date_range
                    series_df = series_df[
                        (series_df["obs_date"].dt.date >= start_d)
                        & (series_df["obs_date"].dt.date <= end_d)
                    ]

        if series_df.empty:
            st.warning("No observations match the selected filters.")
        else:
            unit_label = series_df["unit"].iloc[0]
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Readings", len(series_df))
            m2.metric("Minimum", f"{series_df['value'].min():.3f} {unit_label}")
            m3.metric("Average", f"{series_df['value'].mean():.3f} {unit_label}")
            m4.metric("Maximum", f"{series_df['value'].max():.3f} {unit_label}")

            if sel_unit == "All greenhouses" and series_df["unit_name"].nunique() > 1:
                pivoted = (
                    series_df.pivot_table(
                        index="obs_date",
                        columns="unit_name",
                        values="value",
                        aggfunc="mean",
                    )
                    .sort_index()
                )
                st.line_chart(pivoted, use_container_width=True)
            else:
                daily_series = (
                    series_df.groupby("obs_date", as_index=True)["value"]
                    .mean()
                    .sort_index()
                    .rename(f"{sel_param} ({unit_label})")
                )
                st.line_chart(daily_series, use_container_width=True)

    st.divider()

    # ----------------------------------------------
    # 4. EXPORT FARM DATA
    # ----------------------------------------------
    st.subheader("Export farm data")

    for table in [
        "farms",
        "units",
        "crop_cycles",
        "observations",
        "harvests",
    ]:
        df = query(f"SELECT * FROM {table}")
        st.download_button(
            f"Download {table}.csv",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"{table}.csv",
            mime="text/csv",
            key=f"download_{table}",
        )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Chain Cooperation | Agricultural Intelligence Engine | "
    "Prototype 0.2. All timestamps and observations are "
    "prototype records. Verify source data before operational use."
)
