import io
import os
import re
import shutil
import time
import zipfile
import pandas as pd
import plotly.express as px
import streamlit as st
from autogen import GroupChat, GroupChatManager
from agents import create_agents
from config import get_groq_config

st.set_page_config(page_title="Groq Multi-Agent Studio", page_icon="🤖", layout="wide")
st.title("🤖 Groq Multi-Agent Studio (MVP)")
st.caption("Switch between No-Code Real-World Advisors or Autonomous Python Coding Agents.")

os.makedirs("workspace", exist_ok=True)

if "token_logs" not in st.session_state:
    st.session_state["token_logs"] = []

PRESETS = {
    "💡 Strategy & Research Advisors (No Code - Real Picture)": {
        "exec": False,
        "a1_name": "Analyst",
        "a1_role": "Give clear, practical, real-world insights in plain English. NEVER write Python code, bash commands, or <tool_call> tags.",
        "a2_name": "Advisor",
        "a2_role": "Challenge Analyst's points, highlight hidden risks, and summarize the real picture with actionable bullet points. NEVER write code or <tool_call> tags.",
        "prompt": "Give me the real picture: what are the practical pros, cons, startup costs in INR, and hidden risks of launching a cloud kitchen in Visakhapatnam in 2027?",
    },
    "💻 Software Dev Team (Coder + QA)": {
        "exec": True,
        "a1_name": "Dev",
        "a1_role": "You are a senior Python developer. Write short, working Python scripts (<30 lines) inside ```python blocks using open('filename', 'w'). Never use <tool_call> tags.",
        "a2_name": "Reviewer",
        "a2_role": "You are a QA engineer. Review Dev's code and write short verification tests (<30 lines) inside ```python blocks. Never use <tool_call> tags.",
        "prompt": "Build a Python script `password_tool.py` that generates strong random passwords and checks strength, then run a quick test.",
    },
    "📊 File & Log Investigator (Upload Your File)": {
        "exec": True,
        "a1_name": "Analyst",
        "a1_role": "Write a short Python script (<30 lines) inside a ```python block to read the uploaded file in the current directory and save findings to `report.md`.",
        "a2_name": "Reporter",
        "a2_role": "Verify `report.md` was created and summarize the key takeaways in plain English.",
        "prompt": "Read the uploaded file in the current directory, extract the most important patterns, errors, or totals, and save a clean summary to `report.md`.",
    },
}

def render_plotly_analytics(logs: list, placeholder=None, key_suffix: str = "final"):
    if not logs:
        return

    target = placeholder.container() if placeholder is not None else st.container()
    with target:
        st.divider()
        st.subheader("📊 Live Token Usage & Agent Analytics (Plotly)")
        df_tokens = pd.DataFrame(logs)

        total_used = int(df_tokens["Total Turn Tokens"].sum())
        total_out = int(df_tokens["Output Tokens"].sum())
        tpm_pct = min(round((total_used / 8000) * 100, 1), 100.0)

        m1, m2, m3 = st.columns(3)
        m1.metric("Total Tokens Used", f"{total_used:,}")
        m2.metric("Generated Output Tokens", f"{total_out:,}")
        m3.metric("Groq 8k TPM Quota Used", f"{tpm_pct}%")

        col_chart1, col_chart2 = st.columns(2)
        with col_chart1:
            fig_turns = px.bar(
                df_tokens,
                x="Turn",
                y=["Input Context Tokens", "Output Tokens"],
                title="Tokens Per Turn (Context Growth vs. Output)",
                labels={"value": "Tokens", "variable": "Token Type"},
                barmode="stack",
                color_discrete_map={"Input Context Tokens": "#4C78A8", "Output Tokens": "#F58518"},
            )
            fig_turns.update_layout(height=340, legend_title_text="")
            st.plotly_chart(fig_turns, use_container_width=True, key=f"turns_chart_{key_suffix}")

        with col_chart2:
            agent_df = df_tokens.groupby("Agent", as_index=False)[["Total Turn Tokens"]].sum()
            fig_agents = px.pie(
                agent_df,
                names="Agent",
                values="Total Turn Tokens",
                title="Token Share by Agent",
                hole=0.45,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_agents.update_traces(textposition="inside", textinfo="percent+label")
            fig_agents.update_layout(height=340)
            st.plotly_chart(fig_agents, use_container_width=True, key=f"agent_chart_{key_suffix}")

with st.sidebar:
    st.header("🔑 1. API & Model")
    user_api_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free key at groq.com.",
    )
    model_choice = st.selectbox(
        "Groq Model",
        options=["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
        index=0,
        help="openai/gpt-oss-120b gives the cleanest plain-English reasoning and code.",
    )
    pace_delay = st.slider("Rate-Limit Pacing (sec/turn)", min_value=0, max_value=10, value=3)

    st.header("🎭 2. Choose Mode")
    selected_preset = st.selectbox("Workflow Mode", list(PRESETS.keys()))
    preset_data = PRESETS[selected_preset]

    allow_exec = st.checkbox(
        "Allow Python Code Execution",
        value=preset_data["exec"],
        help="Automatically unchecked in No-Code Advisor mode.",
    )

    with st.expander("Customize Agent Personas"):
        a1_name = st.text_input("Agent 1 Name", value=preset_data["a1_name"])
        a1_role = st.text_area("Agent 1 Instructions", value=preset_data["a1_role"], height=80)
        a2_name = st.text_input("Agent 2 Name", value=preset_data["a2_name"])
        a2_role = st.text_area("Agent 2 Instructions", value=preset_data["a2_role"], height=80)

    st.header("📂 3. Workspace Files")
    uploaded_file = st.file_uploader("Upload your own file (optional)")
    if uploaded_file is not None:
        save_path = os.path.join("workspace", uploaded_file.name)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.success(f"Saved `{uploaded_file.name}` to workspace/")

    if st.button("🗑️ Clear Workspace", use_container_width=True):
        shutil.rmtree("workspace", ignore_errors=True)
        os.makedirs("workspace", exist_ok=True)
        st.session_state["token_logs"] = []
        st.toast("Workspace & graphs cleared!")

    st.header("⚙️ 4. Ask / Run")
    max_rounds = st.slider("Max Conversation Rounds", min_value=4, max_value=16, value=6)
    prompt = st.text_area("Your Question or Task", value=preset_data["prompt"], height=110)
    start_btn = st.button("🚀 Start", type="primary", use_container_width=True)

live_chart_placeholder = st.empty()

if start_btn:
    secret_key = ""
    try:
        secret_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        secret_key = ""

    api_key = user_api_key.strip() or secret_key
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
        st.stop()

    st.session_state["token_logs"] = []
    groq_config = get_groq_config(api_key, model_name=model_choice)
    agent1, agent2, executor = create_agents(
        groq_config,
        agent1_name=a1_name.strip() or "Agent1",
        agent1_role=a1_role,
        agent2_name=a2_name.strip() or "Agent2",
        agent2_role=a2_role,
        allow_code_execution=allow_exec,
    )

    avatars = {agent1.name: "🧠", agent2.name: "💡", "Executor": "⚙️"}
    progress_bar = st.progress(0, text="Starting...")
    turn_counter = {"count": 0}

    def estimate_tokens(text: str) -> int:
        return max(1, len(text) // 4) if text else 0

    def display_message(recipient, messages, sender, config):
        last_msg = messages[-1]
        speaker = last_msg.get("name") or sender.name
        raw_content = last_msg.get("content", "")
        # Strip any raw XML <tool_call> tags if a model emits them
        content = re.sub(r"</?tool_call>|</?function[^>]*>|</?parameter[^>]*>", "", raw_content).strip()

        turn_counter["count"] += 1
        progress_bar.progress(
            min(turn_counter["count"] / max_rounds, 1.0),
            text=f"Turn {turn_counter['count']} of {max_rounds} — {speaker}...",
        )

        context_tokens = sum(estimate_tokens(m.get("content", "")) for m in messages[:-1])
        output_tokens = estimate_tokens(content)
        total_turn_tokens = (context_tokens + output_tokens) if speaker != "Executor" else 0

        st.session_state["token_logs"].append({
            "Turn": f"T{turn_counter['count']} ({speaker})",
            "Agent": speaker,
            "Input Context Tokens": context_tokens if speaker != "Executor" else 0,
            "Output Tokens": output_tokens if speaker != "Executor" else 0,
            "Total Turn Tokens": total_turn_tokens,
        })

        render_plotly_analytics(
            st.session_state["token_logs"],
            placeholder=live_chart_placeholder,
            key_suffix=f"live_{turn_counter['count']}",
        )

        if content:
            with st.chat_message(speaker, avatar=avatars.get(speaker, "🤖")):
                badge = f" · `{total_turn_tokens:,} tokens`" if speaker != "Executor" else " · `local execution`"
                st.markdown(f"**{speaker}**{badge}")
                st.markdown(content)
            if speaker != "Executor" and pace_delay > 0:
                time.sleep(pace_delay)
        return False, None

    # If No-Code mode is active, only include agent1 and agent2 in the discussion!
    active_agents = [agent1, executor, agent2] if allow_exec else [agent1, agent2]
    groupchat = GroupChat(
        agents=active_agents,
        messages=[],
        max_round=max_rounds,
        speaker_selection_method="round_robin",
    )
    manager = GroupChatManager(groupchat=groupchat, llm_config=groq_config)

    all_participants = [agent1, agent2, executor, manager]
    for agent in [agent1, agent2, executor]:
        agent.register_reply(all_participants, display_message, position=0)

    with st.spinner("Thinking..."):
        try:
            starter = executor if allow_exec else agent1
            starter.initiate_chat(manager, message=prompt)
        except Exception as e:
            progress_bar.empty()
            st.error(f"Stopped: {e}")

    progress_bar.progress(1.0, text=f"Finished in {turn_counter['count']} turns!")
    st.success("Done!")

if not start_btn and st.session_state["token_logs"]:
    render_plotly_analytics(
        st.session_state["token_logs"],
        placeholder=live_chart_placeholder,
        key_suffix="persisted",
    )

# --- WORKSPACE FILES & DOWNLOADS ---
created_files = sorted(
    [f for f in os.listdir("workspace") if os.path.isfile(os.path.join("workspace", f))]
)
if created_files:
    st.divider()
    col1, col2 = st.columns([3, 1])
    with col1:
        st.subheader("📁 Workspace Files (Ready to Download)")
    with col2:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for filename in created_files:
                zf.write(os.path.join("workspace", filename), arcname=filename)
        st.download_button(
            label="📦 Download All (.zip)",
            data=zip_buffer.getvalue(),
            file_name="workspace_bundle.zip",
            mime="application/zip",
            use_container_width=True,
        )

    for idx, filename in enumerate(created_files):
        file_path = os.path.join("workspace", filename)
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            file_content = f.read()

        with st.expander(f"📄 `{filename}`", expanded=True):
            st.download_button(
                label=f"⬇️ Download {filename}",
                data=file_content,
                file_name=filename,
                mime="text/plain",
                key=f"dl_{idx}_{filename}",
            )
            st.code(file_content)
