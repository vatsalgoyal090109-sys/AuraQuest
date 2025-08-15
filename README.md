import json
import os
from datetime import datetime, date
from dateutil import parser as dateparser
import uuid

import pandas as pd
import streamlit as st

APP_TITLE = "AuraQuest"
DATA_FILE = "data.json"
AURA_MAX = 100
BASE_XP = [0, 6, 12, 22, 36, 54]
SKILL_LIST = [
    "Strength", "Endurance", "Discipline", "Willpower", "Focus",
    "Knowledge", "Creativity", "Music", "Art", "Coding", "Social",
    "Finance", "Mindfulness", "Reflexes", "Speed"
]


def now_ts():
    return datetime.now()


def today_str():
    return date.today().isoformat()


def next_level_xp(level):
    return int(100 * (1.25 ** (level - 1)))


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    else:
        data = {}

    if not data:
        data = {
            "profile": {
                "name": "Player",
                "level": 1,
                "xp": 0,
                "next_xp": next_level_xp(1),
                "aura_real": 0,
                "streak": 0,
                "last_active_date": today_str(),
            },
            "skills": {s: {"xp": 0, "level": 1, "next_xp": next_level_xp(1)} for s in SKILL_LIST},
            "quests": [],
            "stats": {"completed": 0, "failed": 0},
            "timeline": [],
            "achievements": {},
            "music": {"name": None, "bytes": None},
        }
    return data


def make_serializable_for_save(data):
    copy = {
        "profile": dict(data.get("profile", {})),
        "skills": {k: dict(v) for k, v in data.get("skills", {}).items()},
        "quests": [dict(q) for q in data.get("quests", [])],
        "stats": dict(data.get("stats", {})),
        "timeline": list(data.get("timeline", [])),
        "achievements": dict(data.get("achievements", {})),
        "music": {"name": data.get("music", {}).get("name"), "bytes": None},
    }
    for q in copy["quests"]:
        if "history" in q:
            q["history"] = [dict(h) for h in q["history"]]
    return copy


def save_data(data):
    safe = make_serializable_for_save(data)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(safe, f, ensure_ascii=False, indent=2)


def real_aura(data):
    return data.get("profile", {}).get("aura_real", 0)


def daily_completes(data, day=None):
    if day is None:
        day = today_str()
    return sum(1 for q in data.get("quests", []) if any(h.get("action") == "complete" and h.get("date", "").startswith(day) for h in q.get("history", [])))


def daily_fails(data, day=None):
    if day is None:
        day = today_str()
    return sum(1 for q in data.get("quests", []) if any(h.get("action") == "fail" and h.get("date", "").startswith(day) for h in q.get("history", [])))


def snapshot_day(data):
    day = today_str()
    tl = data.setdefault("timeline", [])
    entry = next((e for e in tl if e.get("date") == day), None)
    snap = {
        "date": day,
        "aura": real_aura(data),
        "completed": daily_completes(data, day),
        "failed": daily_fails(data, day),
        "level": data.get("profile", {}).get("level", 1),
    }
    if entry:
        entry.update(snap)
    else:
        tl.append(snap)


def roll_over_habits(data):
    prof = data.setdefault("profile", {})
    last = prof.get("last_active_date")
    t = today_str()
    if last != t:
        try:
            last_dt = dateparser.parse(last).date() if last else date.today()
        except Exception:
            last_dt = date.today()
        delta = (date.today() - last_dt).days
        if delta > 1:
            prof["streak"] = 0
        for q in data.get("quests", []):
            if q.get("is_habit") and q.get("status") in ("completed", "failed"):
                q["status"] = "open"
                q["due"] = t
        prof["last_active_date"] = t


def adjust_profile_xp_and_level(data, add_xp):
    prof = data.setdefault("profile", {})
    prof["xp"] = prof.get("xp", 0) + int(add_xp)
    prof["next_xp"] = prof.get("next_xp", next_level_xp(1))
    while prof["xp"] >= prof["next_xp"]:
        prof["xp"] -= prof["next_xp"]
        prof["level"] = prof.get("level", 1) + 1
        prof["next_xp"] = next_level_xp(prof["level"])


def adjust_skill_xp_and_level(skill, data, add_xp):
    skills = data.setdefault("skills", {})
    if skill not in skills:
        skills[skill] = {"xp": 0, "level": 1, "next_xp": next_level_xp(1)}
    s = skills[skill]
    s["xp"] = s.get("xp", 0) + int(add_xp)
    s["next_xp"] = s.get("next_xp", next_level_xp(1))
    while s["xp"] >= s["next_xp"]:
        s["xp"] -= s["next_xp"]
        s["level"] = s.get("level", 1) + 1
        s["next_xp"] = next_level_xp(s["level"])


def add_quest(data, title, skill, difficulty, due, is_habit):
    q = {
        "id": str(uuid.uuid4()),
        "title": title.strip(),
        "skill": skill,
        "difficulty": int(difficulty),
        "due": due,
        "is_habit": bool(is_habit),
        "created": now_ts().isoformat(),
        "status": "open",
        "history": [],
    }
    data.setdefault("quests", []).append(q)
    return q


def record_history(q, action):
    q.setdefault("history", []).append({"date": now_ts().isoformat(), "action": action})


def complete_quest(data, q):
    if q.get("status") != "open":
        return
    diff = max(1, min(5, int(q.get("difficulty", 1))))
    aura_gain = BASE_XP[diff]
    xp_gain = BASE_XP[diff] * 2
    data.setdefault("profile", {})
    data["profile"]["aura_real"] = real_aura(data) + aura_gain
    adjust_profile_xp_and_level(data, xp_gain)
    adjust_skill_xp_and_level(q.get("skill", "Knowledge"), data, xp_gain)
    q["status"] = "completed"
    stats = data.setdefault("stats", {})
    stats["completed"] = stats.get("completed", 0) + 1
    record_history(q, "complete")
    data["profile"]["streak"] = data["profile"].get("streak", 0) + 1


def fail_quest(data, q):
    if q.get("status") != "open":
        return
    diff = max(1, min(5, int(q.get("difficulty", 1))))
    aura_loss = BASE_XP[diff]
    data.setdefault("profile", {})
    data["profile"]["aura_real"] = max(0, real_aura(data) - aura_loss)
    q["status"] = "failed"
    stats = data.setdefault("stats", {})
    stats["failed"] = stats.get("failed", 0) + 1
    record_history(q, "fail")
    add_quest(
        data,
        title="Penalty: 10-minute cleanup & 10 push-ups",
        skill="Discipline",
        difficulty=max(1, diff - 1),
        due=today_str(),
        is_habit=False,
    )


def check_achievements(data):
    bank = {
        "First Quest": lambda d: d.get("stats", {}).get("completed", 0) >= 1,
        "On a Roll (Streak 3)": lambda d: d.get("profile", {}).get("streak", 0) >= 3,
        "Committed (10 completes)": lambda d: d.get("stats", {}).get("completed", 0) >= 10,
        "No Quitter (0 fails today)": lambda d: daily_fails(d) == 0 and daily_completes(d) >= 1,
        "Aura 200": lambda d: real_aura(d) >= 200,
    }
    unlocked = []
    for name, rule in bank.items():
        if data.get("achievements", {}).get(name):
            continue
        try:
            if rule(data):
                data.setdefault("achievements", {})[name] = True
                unlocked.append(name)
        except Exception:
            pass
    return unlocked


def aura_bar_ui(data):
    aura = real_aura(data)
    shown = min(AURA_MAX, aura)
    st.progress(shown / AURA_MAX)
    st.write(f"Aura: {aura} / {AURA_MAX}")


def level_badge(level):
    if level >= 60:
        return "S+"
    elif level >= 45:
        return "S"
    elif level >= 35:
        return "A"
    elif level >= 25:
        return "B"
    elif level >= 15:
        return "C"
    elif level >= 8:
        return "D"
    else:
        return "E"


def skills_table(data):
    rows = []
    for s, v in data.get("skills", {}).items():
        rows.append({
            "Skill": s,
            "Level": v.get("level", 1),
            "XP": v.get("xp", 0),
            "Next XP": v.get("next_xp", next_level_xp(1)),
        })
    if rows:
        df = pd.DataFrame(rows).sort_values(["Level", "XP"], ascending=[False, False])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No skills yet.")


def timeline_df(data):
    df = pd.DataFrame(data.get("timeline", []))
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


st.set_page_config(page_title=APP_TITLE, page_icon="⚡", layout="wide")
st.title("⚡ AuraQuest — Gamified To-Do & Habits")

DATA = load_data()
roll_over_habits(DATA)

with st.sidebar:
    st.header("Player")
    name = st.text_input("Name", value=DATA.get("profile", {}).get("name", "Player"))
    if name != DATA.get("profile", {}).get("name"):
        DATA.setdefault("profile", {})["name"] = name
    st.write(f"Level **{DATA.get('profile', {}).get('level', 1)}** · Rank **{level_badge(DATA.get('profile', {}).get('level', 1))}**")

    aura_bar_ui(DATA)

    st.divider()
    st.subheader("Background Music")
    music = st.file_uploader("Upload MP3/Audio (optional)")
    if music is not None:
        DATA.setdefault("music", {})["name"] = music.name
        DATA["music"]["bytes"] = music.getvalue()
    if DATA.get("music", {}).get("bytes"):
        try:
            st.audio(DATA["music"]["bytes"], format="audio/mp3")
            st.caption(f"Playing: {DATA['music']['name']}")
        except Exception:
            st.warning("Unable to play uploaded audio in this environment.")

    st.divider()
    st.subheader("Quick Add Quest")
    qt = st.text_input("Title", key="qtitle")
    qskill = st.selectbox("Skill", SKILL_LIST, key="qskill")
    qdiff = st.slider("Difficulty", 1, 5, 3, key="qdiff")
    qdue = st.date_input("Due", value=date.today(), key="qdue")
    qis_habit = st.checkbox("Make it a Daily Habit", value=False, key="qis_habit")
    if st.button("Add", use_container_width=True):
        if qt.strip():
            add_quest(DATA, qt, qskill, qdiff, qdue.isoformat(), qis_habit)
            st.success("Quest added!")
        else:
            st.error("Please enter a title.")

tab_dash, tab_quests, tab_habits, tab_stats, tab_ach, tab_settings = st.tabs([
    "Dashboard", "Quests", "Habits", "Stats", "Achievements", "Settings"
])

with tab_dash:
    st.subheader("Today at a glance")
    col1, col2, col3 = st.columns([1.2, 1, 1])
    with col1:
        st.markdown("**Open Quests (including today's habits)**")
        open_quests = [q for q in DATA.get("quests", []) if q.get("status") == "open"]
        if open_quests:
            for q in open_quests:
                with st.expander(f"{q.get('title')} · {q.get('skill')} · Diff {q.get('difficulty')} · Due {q.get('due')}"):
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("✅ Complete", key=f"done_{q['id']}"):
                            complete_quest(DATA, q)
                            st.success("Completed! Aura +XP gained.")
                    with c2:
                        if st.button("❌ Fail", key=f"fail_{q['id']}"):
                            fail_quest(DATA, q)
                            st.error("Failed. Aura decreased. Penalty quest added.")
        else:
            st.info("No open quests. Add some from the sidebar or Quests tab.")

    with col2:
        st.markdown("**Skills**")
        skills_table(DATA)

    with col3:
        st.markdown("**Counters (Today)**")
        st.metric("Completed", daily_completes(DATA))
        st.metric("Failed", daily_fails(DATA))
        st.metric("Streak", DATA.get("profile", {}).get("streak", 0))

with tab_quests:
    st.subheader("All Quests")
    fcol1, fcol2, fcol3 = st.columns(3)
    with fcol1:
        f_status = st.selectbox("Status", ["All", "open", "completed", "failed"], index=0)
    with fcol2:
        f_skill = st.selectbox("Skill", ["All"] + SKILL_LIST)
    with fcol3:
        f_sort = st.selectbox("Sort by", ["due", "created", "difficulty"], index=0)

    quests = list(DATA.get("quests", []))
    if f_status != "All":
        quests = [q for q in quests if q.get("status") == f_status]
    if f_skill != "All":
        quests = [q for q in quests if q.get("skill") == f_skill]
    try:
        quests = sorted(quests, key=lambda q: q.get(f_sort, ""))
    except Exception:
        pass

    for q in quests:
        badge = "Habit" if q.get("is_habit") else "Quest"
        with st.expander(f"{badge}: {q.get('title')} · {q.get('skill')} · Diff {q.get('difficulty')} · Due {q.get('due')} · Status {q.get('status')}"):
            st.write("History:")
            if q.get("history"):
                for h in q.get("history", []):
                    st.write(f"• {h.get('action')} on {h.get('date')}")
            else:
                st.caption("No history yet.")
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("✅ Complete", key=f"q_done_{q['id']}", disabled=q.get('status')!="open"):
                    complete_quest(DATA, q)
                    st.success("Completed!")
            with c2:
                if st.button("❌ Fail", key=f"q_fail_{q['id']}", disabled=q.get('status')!="open"):
                    fail_quest(DATA, q)
                    st.error("Failed.")
            with c3:
                if st.button("🗑️ Delete", key=f"q_del_{q['id']}"):
                    DATA["quests"] = [qq for qq in DATA.get("quests", []) if qq.get("id") != q.get("id")]
                    st.info("Deleted.")

with tab_habits:
    st.subheader("Daily Habits")
    habits = [q for q in DATA.get("quests", []) if q.get("is_habit")]
    if not habits:
        st.info("Mark a quest as 'Daily Habit' when creating it, or add from sidebar.")
    for q in habits:
        with st.expander(f"{q.get('title')} · {q.get('skill')} · Diff {q.get('difficulty')} · Due {q.get('due')} · Status {q.get('status')}"):
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ Complete", key=f"h_done_{q['id']}", disabled=q.get('status')!="open"):
                    complete_quest(DATA, q)
                    st.success("Habit done for today!")
            with c2:
                if st.button("❌ Fail", key=f"h_fail_{q['id']}", disabled=q.get('status')!="open"):
                    fail_quest(DATA, q)
                    st.error("Habit failed today.")

with tab_stats:
    st.subheader("Stats & Charts")
    snapshot_day(DATA)
    df = timeline_df(DATA)
    if df.empty:
        st.info("No data yet. Complete or fail some quests to build history.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Aura Over Time**")
            st.line_chart(df.set_index("date")["aura"], use_container_width=True)
        with c2:
            st.markdown("**Completions vs Fails (daily)**")
            st.bar_chart(df.set_index("date")[ ["completed", "failed"] ], use_container_width=True)
        st.divider()
        st.markdown("**Skill Levels**")
        skills_table(DATA)

with tab_ach:
    st.subheader("Achievements")
    unlocked = check_achievements(DATA)
    if unlocked:
        for a in unlocked:
            st.success(f"Unlocked: {a} 🎉")
    have = [k for k, v in DATA.get("achievements", {}).items() if v]
    pending = [k for k in ["First Quest", "On a Roll (Streak 3)", "Committed (10 completes)", "No Quitter (0 fails today)", "Aura 200"] if k not in have]
    if have:
        st.markdown("### Unlocked")
        for a in have:
            st.write(f"✅ {a}")
    if pending:
        st.markdown("### Locked")
        for a in pending:
            st.write(f"🔒 {a}")

with tab_settings:
    st.subheader("Settings & Backup")
    colA, colB = st.columns(2)
    with colA:
        if st.button("Backup → Download data.json"):
            st.download_button("Download data.json", data=json.dumps(make_serializable_for_save(DATA), indent=2), file_name="data.json", mime="application/json")
    with colB:
        up = st.file_uploader("Restore from data.json")
        if up is not None:
            try:
                restored = json.loads(up.read().decode("utf-8"))
                if all(k in restored for k in ["profile", "skills", "quests", "stats"]):
                    DATA.update(restored)
                    st.success("Data restored.")
                else:
                    st.error("Invalid backup file.")
            except Exception as e:
                st.error(f"Restore failed: {e}")
    st.divider()
    if st.button("Reset (danger)"):
        if st.checkbox("I understand this will erase my data"):
            if os.path.exists(DATA_FILE):
                os.remove(DATA_FILE)
            st.warning("Data file removed. Restart the app.")

save_data(DATA)
