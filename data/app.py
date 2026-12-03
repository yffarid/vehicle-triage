"""Service queue: tagged and booked messages, plus a 'Tag and book' box for new ones.

Run with:  streamlit run app.py
Expects, in the same folder (or set the paths in the sidebar):
  - service slots schedule.xlsx                          (sheet "Schedule")
  - Overnight_Fault_Message_Batch__16_November_2026_.csv (has received_at)
  - Open_Service_Slots__Week_of_16-21_November_2026.csv  (the open slots)

New bookings live in this browser session only. Nothing is written back to the
input files.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

SCHEDULE_FILE = "service slots schedule.xlsx"
MESSAGES_FILE = "Overnight_Fault_Message_Batch__16_November_2026_.csv"
SLOTS_FILE = "Open_Service_Slots__Week_of_16-21_November_2026.csv"
TAG_ORDER = ["safety_urgent", "soon", "routine"]
QUEUE_COLUMNS = ["message_id", "urgency_tag", "received_at", "owner_name", "message",
                 "service_date", "slot_timing", "slot_id", "fix_path", "booking_note"]

# fix_path -> slot_type (same mapping used to build the schedule)
ROUTINE_SLOT_TYPE = {
    "service_if_issue_persisting": "remote_ota_or_diagnostic",
    "self_handbook_utilised": "support_callback",
}
MAX_SHARED = 3  # routine messages may share a slot, up to 3

st.set_page_config(page_title="Service queue", layout="wide")


# ---------------------------------------------------------------------------
# Your code in src/vehicle_triage: find it, put it on the import path, load .env
# ---------------------------------------------------------------------------
def _project_root() -> Path | None:
    here = Path(__file__).resolve().parent
    for p in [here, *here.parents]:
        if (p / "src" / "vehicle_triage").is_dir():
            return p
    return None


_ROOT = _project_root()
if _ROOT is not None:
    sys.path.insert(0, str(_ROOT / "src"))
    try:
        from dotenv import load_dotenv
        load_dotenv(_ROOT / ".env")   # so OPENROUTER_API_KEY is found
    except ImportError:
        pass


def run_model(message_text: str) -> dict:
    """Your classifier (classify_with_retry -> TriageResult), returned as plain strings."""
    if _ROOT is None:
        raise RuntimeError("Could not find src/vehicle_triage above this app.py")
    from vehicle_triage.classify import classify_with_retry
    result = classify_with_retry(message_text)
    return {"urgency_tag": result.urgency_tag.value, "fix_path": result.fix_path.value}


# ---------------------------------------------------------------------------
# Booking: earliest free slot of the right type (same rules as the schedule)
# ---------------------------------------------------------------------------
def _timing(row) -> str:
    start = datetime.strptime(row["slot_start_time"], "%H:%M")
    end = start + timedelta(minutes=int(row["duration_minutes"]))
    return f"{start:%H:%M}-{end:%H:%M}"


def book_slot(slots: pd.DataFrame, tagged: dict, occupancy: pd.Series) -> dict:
    """Pick a slot for one message.

    safety_urgent -> earliest free mobile_service_visit or service_center_bay
                     (mobile first at the same start time)
    soon          -> earliest free service_center_bay
    routine       -> earliest slot of its type with fewer than 3 bookings
    occupancy = bookings per slot_id already in the queue.
    """
    s = slots[slots["status"] == "open"].copy()
    s["booked"] = s["slot_id"].map(occupancy).fillna(0).astype(int)
    tag, path = tagged["urgency_tag"], tagged["fix_path"]

    if tag == "safety_urgent":
        s = s[s["slot_type"].isin(["mobile_service_visit", "service_center_bay"]) & (s["booked"] == 0)]
        s["pref"] = (s["slot_type"] != "mobile_service_visit").astype(int)
    elif tag == "soon":
        s = s[(s["slot_type"] == "service_center_bay") & (s["booked"] == 0)]
        s["pref"] = 0
    else:
        s = s[(s["slot_type"] == ROUTINE_SLOT_TYPE[path]) & (s["booked"] < MAX_SHARED)]
        s["pref"] = 0
    if s.empty:
        raise RuntimeError(f"No free slot left for a {tag} / {path} message this week.")

    pick = s.sort_values(["slot_date", "slot_start_time", "pref", "slot_id"]).iloc[0]
    return {"slot_id": pick["slot_id"], "slot_timing": _timing(pick), "service_date": pick["slot_date"]}


# ---------------------------------------------------------------------------
def sort_queue(df: pd.DataFrame) -> pd.DataFrame:
    """safety_urgent, then soon, then routine; earliest received_at first inside each tag."""
    df = df.copy()
    df["received_at"] = pd.to_datetime(df["received_at"])
    df["urgency_tag"] = pd.Categorical(df["urgency_tag"], categories=TAG_ORDER, ordered=True)
    return df.sort_values(["urgency_tag", "received_at", "message_id"]).reset_index(drop=True)


def next_message_id(df: pd.DataFrame) -> str:
    nums = pd.to_numeric(df["message_id"].str.extract(r"(\d+)$")[0], errors="coerce")
    return f"MSG-{int(nums.max()) + 1}"


@st.cache_data
def load(schedule_path: str, messages_path: str) -> pd.DataFrame:
    sched = pd.read_excel(schedule_path, sheet_name="Schedule")
    msgs = pd.read_csv(messages_path, usecols=["message_id", "received_at"])
    return sched.merge(msgs, on="message_id", how="left", validate="one_to_one")


@st.cache_data
def load_slots(slots_path: str) -> pd.DataFrame:
    return pd.read_csv(slots_path)


st.title("Overnight fault message queue")

with st.sidebar:
    st.header("Data files")
    schedule_path = st.text_input("Schedule workbook", SCHEDULE_FILE)
    messages_path = st.text_input("Messages CSV", MESSAGES_FILE)
    slots_path = st.text_input("Open slots CSV", SLOTS_FILE)

try:
    base = load(schedule_path, messages_path)
    slots = load_slots(slots_path)
except Exception as e:
    st.error(f"Could not load the data: {e}")
    st.stop()

if "new_rows" not in st.session_state:
    st.session_state.new_rows = []

# ---- tag and book a pasted message ----
st.subheader("Tag and book a new message")
owner = st.text_input("Owner name (optional)")
text = st.text_area("Paste the message", height=140)
if st.button("Tag and book", type="primary"):
    if not text.strip():
        st.warning("Paste a message first.")
    else:
        combined = pd.concat([base, pd.DataFrame(st.session_state.new_rows)], ignore_index=True)
        mid = next_message_id(combined)
        try:
            with st.spinner("Classifying..."):
                tagged = run_model(text.strip())
            booking = book_slot(slots, tagged, combined["slot_id"].value_counts())
        except Exception as e:
            st.error(f"Could not tag and book this message: {e}")
        else:
            st.session_state.new_rows.append({
                "message_id": mid,
                "owner_name": owner.strip() or None,
                "message": text.strip(),
                "slot_id": booking["slot_id"],
                "slot_timing": booking["slot_timing"],
                "service_date": pd.to_datetime(booking["service_date"]),
                "urgency_tag": tagged["urgency_tag"],
                "fix_path": tagged["fix_path"],
                "received_at": datetime.now(),   # the moment it was pasted
                "booking_note": "Added from the page (Tag and book)",
            })
            st.success(f"{mid} tagged {tagged['urgency_tag']} ({tagged['fix_path']}) and booked into "
                       f"{booking['slot_id']}: {booking['service_date']} {booking['slot_timing']}.")

df = pd.concat([base, pd.DataFrame(st.session_state.new_rows)], ignore_index=True)
df = sort_queue(df)

if df["received_at"].isna().any():
    st.warning(f"{int(df['received_at'].isna().sum())} messages have no received_at and sort last in their tag.")

# ---- count bar ----
counts = df["urgency_tag"].value_counts().reindex(TAG_ORDER, fill_value=0)
cols = st.columns(len(TAG_ORDER) + 1)
cols[0].metric("Total", len(df))
for col, tag in zip(cols[1:], TAG_ORDER):
    col.metric(tag, int(counts[tag]))
st.bar_chart(counts.rename("messages"), x_label="urgency_tag", y_label="messages")

# ---- queue ----
selected = st.multiselect("Show tags", TAG_ORDER, default=TAG_ORDER)
view = df[df["urgency_tag"].isin(selected)]

st.subheader(f"Queue ({len(view)} messages)")
st.caption("Order: safety_urgent, then soon, then routine. Earliest received_at first within each tag.")
st.dataframe(
    view[QUEUE_COLUMNS],
    use_container_width=True,
    hide_index=True,
    column_config={
        "received_at": st.column_config.DatetimeColumn("received_at", format="YYYY-MM-DD HH:mm:ss"),
        "service_date": st.column_config.DateColumn("service_date", format="YYYY-MM-DD"),
        "message": st.column_config.TextColumn("message", width="large"),
        "booking_note": st.column_config.TextColumn("booking_note", width="large"),
    },
)
