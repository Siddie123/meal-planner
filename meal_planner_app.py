"""
Mumbai Household Weekly Meal Planner
--------------------------------------
A Streamlit app to plan Brunch & Dinner for every day of the week,
with seasonal tags, edit/delete controls, and JSON-based persistence.

Run:
    pip install streamlit
    streamlit run meal_planner_app.py
"""

import streamlit as st
import json
import os
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

# ----------------------------------------------------------------------
# CONFIG
# ----------------------------------------------------------------------
st.set_page_config(
    page_title="Mumbai Weekly Meal Planner",
    page_icon="🍛",
    layout="wide",
    initial_sidebar_state="expanded",
)

SHEET_NAME = "Mumbai Meal Plan"  # must match the exact name of your Google Sheet
WORKSHEET_NAME = "MealPlan"      # tab name inside the sheet (auto-created if missing)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEAL_SLOTS = ["Brunch", "Dinner"]
SEASONAL_TAGS = [
    "None",
    "Summer Special",
    "Monsoon Comfort",
    "Winter Warmer",
    "Festive Special",
    "Quick & Light",
]

# Some seasonal Mumbai dish suggestions to speed up entry
DISH_SUGGESTIONS = [
    "Misal Pav", "Vada Pav", "Pav Bhaji", "Sabudana Khichdi", "Poha",
    "Sol Kadhi with Rice", "Bombil Fry", "Prawn Curry & Rice", "Bombay Sandwich",
    "Kothimbir Vadi", "Puran Poli", "Modak", "Bhel Puri", "Dabeli",
    "Amti & Bhakri", "Kolhapuri Chicken", "Malvani Fish Curry", "Thalipeeth",
    "Batata Vada", "Frankie Roll", "Custom Dish...",
]

# ----------------------------------------------------------------------
# PERSISTENCE HELPERS
# ----------------------------------------------------------------------
def empty_plan():
    return {day: {slot: {"dish": "", "tag": "None"} for slot in MEAL_SLOTS} for day in DAYS}


@st.cache_resource(show_spinner=False)
def get_gsheet_client():
    """
    Authenticates using the service account credentials stored in
    Streamlit secrets (st.secrets["gcp_service_account"]) and returns
    the worksheet object to read/write. Cached so we don't re-auth
    on every rerun.
    """
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)

    sh = client.open(SHEET_NAME)
    try:
        worksheet = sh.worksheet(WORKSHEET_NAME)
    except gspread.WorksheetNotFound:
        worksheet = sh.add_worksheet(title=WORKSHEET_NAME, rows=20, cols=5)
        worksheet.update(values=[["Day", "Slot", "Dish", "Tag"]], range_name="A1")  # header row

    return worksheet


def load_plan():
    """
    Loads the plan from Google Sheets. If secrets aren't configured
    (e.g. running locally without setup yet), falls back to an empty
    in-memory plan so the app still runs.
    """
    plan = empty_plan()
    try:
        worksheet = get_gsheet_client()
        records = worksheet.get_all_records()  # list of dicts using header row
        for row in records:
            day = row.get("Day")
            slot = row.get("Slot")
            dish = row.get("Dish", "")
            tag = row.get("Tag", "None")
            if day in plan and slot in plan.get(day, {}):
                plan[day][slot] = {"dish": dish, "tag": tag if tag else "None"}
    except Exception as e:
        st.sidebar.warning(
            "⚠️ Google Sheets not connected yet — using a temporary in-memory plan. "
            "Set up secrets to enable saving. "
            f"(Details: {e})"
        )
    return plan


def save_plan(plan):
    """
    Overwrites the entire worksheet with the current plan.
    Simple and reliable for a small weekly chart (14 rows max).
    """
    try:
        worksheet = get_gsheet_client()
        rows = [["Day", "Slot", "Dish", "Tag"]]
        for day in DAYS:
            for slot in MEAL_SLOTS:
                meal = plan[day][slot]
                rows.append([day, slot, meal["dish"], meal["tag"]])
        worksheet.clear()
        worksheet.update(values=rows, range_name="A1")
    except Exception as e:
        st.sidebar.error(f"⚠️ Could not save to Google Sheets: {e}")


# ----------------------------------------------------------------------
# SESSION STATE INIT
# ----------------------------------------------------------------------
if "plan" not in st.session_state:
    st.session_state.plan = load_plan()

if "last_saved" not in st.session_state:
    st.session_state.last_saved = None


def persist():
    """Save current plan to session state AND disk."""
    save_plan(st.session_state.plan)
    st.session_state.last_saved = datetime.now().strftime("%d %b %Y, %I:%M %p")


# ----------------------------------------------------------------------
# STYLING
# ----------------------------------------------------------------------
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.1rem;
        font-weight: 800;
        color: #d84315;
        margin-bottom: 0;
    }
    .sub-header {
        color: #6d4c41;
        margin-top: -8px;
        font-size: 0.95rem;
    }
    .meal-card {
        background-color: #fff8f0;
        border: 1px solid #ffe0b2;
        border-radius: 10px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .tag-pill {
        display: inline-block;
        background-color: #ffab91;
        color: white;
        padding: 2px 10px;
        border-radius: 12px;
        font-size: 0.75rem;
        margin-top: 4px;
    }
    .empty-slot {
        color: #a1887f;
        font-style: italic;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------
# HEADER
# ----------------------------------------------------------------------
st.markdown('<p class="main-header">🍛 Mumbai Household Weekly Meal Planner</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Plan Brunch & Dinner for the whole week — seasonal, simple, saved automatically.</p>', unsafe_allow_html=True)
st.divider()

# ----------------------------------------------------------------------
# SIDEBAR — MANAGE MEALS
# ----------------------------------------------------------------------
with st.sidebar:
    st.header("🛠️ Manage Meals")

    action = st.radio(
        "Choose action",
        ["Add / Edit a Meal", "Clear a Single Meal", "Clear a Full Day", "Reset Entire Week"],
    )

    st.divider()

    if action == "Add / Edit a Meal":
        st.subheader("Add or Edit")
        sel_day = st.selectbox("Day", DAYS, key="add_day")
        sel_slot = st.selectbox("Meal Slot", MEAL_SLOTS, key="add_slot")

        current_dish = st.session_state.plan[sel_day][sel_slot]["dish"]
        current_tag = st.session_state.plan[sel_day][sel_slot]["tag"]

        dish_choice = st.selectbox(
            "Pick a suggestion (or choose 'Custom Dish...')",
            DISH_SUGGESTIONS,
            index=DISH_SUGGESTIONS.index(current_dish) if current_dish in DISH_SUGGESTIONS else len(DISH_SUGGESTIONS) - 1,
        )

        if dish_choice == "Custom Dish...":
            dish_name = st.text_input("Enter custom dish name", value=current_dish if current_dish not in DISH_SUGGESTIONS else "")
        else:
            dish_name = dish_choice

        tag_choice = st.selectbox(
            "Seasonal Note / Tag",
            SEASONAL_TAGS,
            index=SEASONAL_TAGS.index(current_tag) if current_tag in SEASONAL_TAGS else 0,
        )

        if st.button("💾 Save Meal", use_container_width=True, type="primary"):
            if dish_name.strip():
                st.session_state.plan[sel_day][sel_slot] = {"dish": dish_name.strip(), "tag": tag_choice}
                persist()
                st.success(f"Saved **{dish_name}** for {sel_slot} on {sel_day}!")
            else:
                st.warning("Please enter a dish name before saving.")

    elif action == "Clear a Single Meal":
        st.subheader("Clear One Meal")
        clr_day = st.selectbox("Day", DAYS, key="clr_day")
        clr_slot = st.selectbox("Meal Slot", MEAL_SLOTS, key="clr_slot")
        if st.button("🗑️ Clear This Meal", use_container_width=True):
            st.session_state.plan[clr_day][clr_slot] = {"dish": "", "tag": "None"}
            persist()
            st.success(f"Cleared {clr_slot} on {clr_day}.")

    elif action == "Clear a Full Day":
        st.subheader("Clear a Whole Day")
        day_to_clear = st.selectbox("Day", DAYS, key="clr_full_day")
        if st.button("🗑️ Clear Entire Day", use_container_width=True):
            for slot in MEAL_SLOTS:
                st.session_state.plan[day_to_clear][slot] = {"dish": "", "tag": "None"}
            persist()
            st.success(f"Cleared all meals for {day_to_clear}.")

    elif action == "Reset Entire Week":
        st.subheader("Start a Fresh Week")
        st.warning("This will wipe the ENTIRE weekly chart. This cannot be undone.")
        confirm = st.checkbox("Yes, I'm sure — start fresh")
        if st.button("🔥 Reset Whole Week", use_container_width=True, type="primary", disabled=not confirm):
            st.session_state.plan = empty_plan()
            persist()
            st.success("Weekly chart has been reset. Time for a new plan!")

    st.divider()
    if st.session_state.last_saved:
        st.caption(f"💾 Last saved: {st.session_state.last_saved}")
    else:
        st.caption("💾 Not saved yet this session.")

# ----------------------------------------------------------------------
# MAIN DASHBOARD — TABS: Weekly View / Table View
# ----------------------------------------------------------------------
tab1, tab2 = st.tabs(["📅 Weekly Card View", "📊 Table View"])

# ---- TAB 1: Card view, mobile-friendly, day-by-day ----
with tab1:
    today_name = datetime.now().strftime("%A")

    for day in DAYS:
        is_today = day == today_name
        header_label = f"**{day}**" + (" 🔸 *Today*" if is_today else "")
        with st.expander(header_label, expanded=is_today):
            cols = st.columns(2)
            for i, slot in enumerate(MEAL_SLOTS):
                meal = st.session_state.plan[day][slot]
                with cols[i]:
                    icon = "🥞" if slot == "Brunch" else "🌙"
                    st.markdown(f"**{icon} {slot}**")
                    if meal["dish"]:
                        tag_html = (
                            f'<span class="tag-pill">{meal["tag"]}</span>'
                            if meal["tag"] and meal["tag"] != "None"
                            else ""
                        )
                        st.markdown(
                            f'<div class="meal-card">{meal["dish"]}<br>{tag_html}</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            '<div class="meal-card empty-slot">Not planned yet</div>',
                            unsafe_allow_html=True,
                        )

# ---- TAB 2: Compact table view ----
with tab2:
    st.subheader("Weekly Chart at a Glance")

    import pandas as pd

    table_data = []
    for day in DAYS:
        row = {"Day": day}
        for slot in MEAL_SLOTS:
            meal = st.session_state.plan[day][slot]
            if meal["dish"]:
                display = meal["dish"]
                if meal["tag"] and meal["tag"] != "None":
                    display += f" ({meal['tag']})"
            else:
                display = "—"
            row[slot] = display
        table_data.append(row)

    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.download_button(
        "⬇️ Download This Week's Plan (JSON)",
        data=json.dumps(st.session_state.plan, indent=2),
        file_name=f"meal_plan_{datetime.now().strftime('%Y%m%d')}.json",
        mime="application/json",
    )

# ----------------------------------------------------------------------
# FOOTER
# ----------------------------------------------------------------------
st.divider()
st.caption(
    "Tip: Use the sidebar to add, edit, or clear meals. "
    "Your plan auto-saves to your connected Google Sheet, "
    "so it survives app restarts and redeploys — accessible from any device."
)
