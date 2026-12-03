"""Service queue: tagged and booked messages, sorted for the service desk.

Run with:  streamlit run app.py
Expects, in the same folder (or set the paths in the sidebar):
  - service slots schedule.xlsx                          (sheet "Schedule")
  - Overnight_Fault_Message_Batch__16_November_2026_.csv (has received_at)
"""
import pandas as pd
import streamlit as st

SCHEDULE_FILE = "service slots schedule.xlsx"
MESSAGES_FILE = "Overnight_Fault_Message_Batch__16_November_2026_.csv"
TAG_ORDER = ["safety_urgent", "soon", "routine"]

st.set_page_config(page_title="Service queue", layout="wide")


@st.cache_data
def load(schedule_path: str, messages_path: str) -> pd.DataFrame:
    sched = pd.read_excel(schedule_path, sheet_name="Schedule")
    msgs = pd.read_csv(messages_path, usecols=["message_id", "received_at"])
    df = sched.merge(msgs, on="message_id", how="left", validate="one_to_one")
    df["received_at"] = pd.to_datetime(df["received_at"])
    df["urgency_tag"] = pd.Categorical(df["urgency_tag"], categories=TAG_ORDER, ordered=True)
    # tag first, then earliest received_at, message_id as a stable tie-break
    return df.sort_values(["urgency_tag", "received_at", "message_id"]).reset_index(drop=True)


st.title("Overnight fault message queue")

with st.sidebar:
    st.header("Data files")
    schedule_path = st.text_input("Schedule workbook", SCHEDULE_FILE)
    messages_path = st.text_input("Messages CSV", MESSAGES_FILE)

try:
    df = load(schedule_path, messages_path)
except Exception as e:
    st.error(f"Could not load the data: {e}")
    st.stop()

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

show = ["message_id", "urgency_tag", "received_at", "owner_name", "message",
        "service_date", "slot_timing", "slot_id", "fix_path", "booking_note"]
st.dataframe(
    view[show],
    use_container_width=True,
    hide_index=True,
    column_config={
        "received_at": st.column_config.DatetimeColumn("received_at", format="YYYY-MM-DD HH:mm"),
        "service_date": st.column_config.DateColumn("service_date", format="YYYY-MM-DD"),
        "message": st.column_config.TextColumn("message", width="large"),
        "booking_note": st.column_config.TextColumn("booking_note", width="large"),
    },
)
