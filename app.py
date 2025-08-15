
import streamlit as st
import pandas as pd
from datetime import datetime
import plotly.express as px
import emoji

st.set_page_config(page_title="AuraQuest", layout="wide")

if "quests" not in st.session_state:
    st.session_state.quests = []

st.title("⚔️ AuraQuest - Gamified To-Do List")

quest_name = st.text_input("Quest name")
quest_area = st.selectbox("Skill Area", ["Workout", "Studies", "Music", "Art", "Other"])
difficulty = st.slider("Difficulty", 1, 10, 5)

if st.button("Add Quest"):
    st.session_state.quests.append({
        "name": quest_name,
        "area": quest_area,
        "difficulty": difficulty,
        "status": "Pending",
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    st.success("Quest added!")

for i, q in enumerate(st.session_state.quests):
    cols = st.columns([3, 2, 1])
    cols[0].write(f"{q['name']} ({q['area']})")
    cols[1].write(f"Difficulty: {q['difficulty']}")
    if cols[2].button("✅", key=f"done{i}"):
        st.session_state.quests[i]["status"] = "Completed"

df = pd.DataFrame(st.session_state.quests)
if not df.empty:
    st.subheader("Quest Progress")
    fig = px.histogram(df, x="area", color="status", barmode="group")
    st.plotly_chart(fig, use_container_width=True)
