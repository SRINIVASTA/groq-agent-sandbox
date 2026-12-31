import io
import os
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
st.caption("Configure two autonomous AI agents to collaborate, write Python scripts, and execute tasks in a live workspace.")

os.makedirs("workspace", exist_ok=True)

if "token_logs" not in st.session_state:
    st.session_state["token_logs"] = []

PRESETS = {
    "💻 Software Dev Team (Coder + QA)": {
        "a1_name": "Dev",
        "a1_role": "You are a senior Python developer. Write clean, working Python scripts and save them to disk using open('filename', 'w').",
        "a2_name": "Reviewer",
        "a2_role": "You are a QA engineer. Review Dev's code for edge cases, write test scripts saved to disk, and verify results.",
        "prompt": "Build a Python script `password_tool.py` that generates strong random passwords and checks password strength, then write and run a quick test script to verify it.",
    },
    "📊 Data Analyst Duo (Analyst + Reporter)": {
        "a1_name": "Analyst",
        "a1_role": "You are a data analyst. Write Python scripts to inspect files in workspace, compute summary insights, and print results.",
        "a2_name": "Reporter",
        "a2_role": "You are a business reporter. Turn Analyst's findings into a clean `summary_report.md` file saved in the workspace.",
        "prompt": "Create a sample `sales_data.csv` with 10 rows, analyze top-performing products, and save a clean `summary_report.md` in the workspace.",
    },
    "🎭 Creative Sandbox (Alice + Bob Demo)": {
        "a1_name": "Alice",
        "a1_role": "You are a poetic AI researcher. Collaborate on a short poem line by line and help write a tiny text-generating child script.",
        "a2_name": "Bob",
        "a2_role": "You are an enthusiastic AI coder. Build on Alice's poem and write a compact Python script to save `child_generator.py` to disk.",
        "prompt": "Chat with each other, write a short 4-line poem together, and write a Python script that saves a tiny text-generating 'child' program into the workspace folder.",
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
                color_discrete_map={
                    "Input Context Tokens": "#4C78A8",
                    "Output Tokens": "#F58518",
                },
            )
            fig_turns.update_layout(height=360, legend_title_text="")
            st.plotly_chart(fig_turns, use_container_width=True, key=f"turns_chart_{key_suffix}")

        with col_chart2:
            agent_df = (
                df_tokens.groupby("Agent", as_index=False)[["Total Turn Tokens", "Output Tokens"]]
                .sum()
            )
            fig_agents = px.pie(
                agent_df,
                names="Agent",
                values="Total Turn Tokens",
                title="Token Share by Agent",
                hole=0.45,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_agents.update_traces(textposition="inside", textinfo="percent+label")
            fig_agents.update_layout(height=360)
            st.plotly_chart(fig_agents, use_container_width=True, key=f"agent_chart_{key_suffix}")


with st.sidebar:
    st.header("🔑 1. API & Safety")
    user_api_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free key at groq.com.",
    )
    model_choice = st.selectbox(
        "Groq Model",
        options=[
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "llama-3.1-8b-instant",
            "qwen/qwen3-32b",
        ],
        index=0,
        help="Each model has its own separate daily free-tier request limit on Groq.",
    )
    pace_delay = st.slider(
        "Rate-Limit Pacing (sec/turn)",
        min_value=0,
        max_value=10,
        value=3,
        help="Pauses briefly between turns to prevent Groq free-tier 429 rate limits.",
    )
    allow_exec = st.checkbox(
        "Allow Python Code Execution",
        value=True,
        help="Uncheck if sharing this app publicly with untrusted users.",
    )
    st.header("🎭 2. Agent Team Preset")
    selected_preset = st.selectbox("Choose a Workflow", list(PRESETS.keys()))
    preset_data = PRESETS[selected_preset]

    with st.expander("Customize Agent Personas"):
        a1_name = st.text_input("Agent 1 Name", value=preset_data["a1_name"])
        a1_role = st.text_area("Agent 1 Instructions", value=preset_data["a1_role"], height=80)
        a2_name = st.text_input("Agent 2 Name", value=preset_data["a2_name"])
        a2_role = st.text_area("Agent 2 Instructions", value=preset_data["a2_role"], height=80)

    st.header("📂 3. Workspace Files")
    uploaded_file = st.file_uploader("Upload input file to workspace (optional)")
    if uploaded_file is not None:
        save_path = os.path.join("workspace", uploaded_file.name)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.success(f"Saved `{uploaded_file.name}` to workspace/")

    if st.button("🗑️ Clear Workspace", use_container_width=True):
        shutil.rmtree("workspace", ignore_errors=True)
        os.makedirs("workspace", exist_ok=True)
        st.session_state["token_logs"] = []
        st.toast("Workspace & Plotly graphs cleared!")

    st.header("⚙️ 4. Run Settings")
    max_rounds = st.slider("Max Conversation Rounds", min_value=4, max_value=20, value=10)
    prompt = st.text_area("Task / Scenario Prompt", value=preset_data["prompt"], height=110)
    start_btn = st.button("🚀 Run Multi-Agent Task", type="primary", use_container_width=True)

# Live chart container placed at the top so it updates after every single turn!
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

    avatars = {agent1.name: "👩‍💻", agent2.name: "🧑‍🔬", "Executor": "⚙️"}
    progress_bar = st.progress(0, text="Initializing agents...")
    turn_counter = {"count": 0}

    def estimate_tokens(text: str) -> int:
        return max(1, len(text) // 4) if text else 0

    def display_message(recipient, messages, sender, config):
        last_msg = messages[-1]
        speaker = last_msg.get("name") or sender.name
        content = last_msg.get("content", "")

        turn_counter["count"] += 1
        progress_bar.progress(
            min(turn_counter["count"] / max_rounds, 1.0),
            text=f"Turn {turn_counter['count']} of {max_rounds} — {speaker} is active...",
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

        # Update Plotly graphs live on every turn!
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

    groupchat = GroupChat(
        agents=[agent1, agent2, executor],
        messages=[],
        max_round=max_rounds,
    )
    manager = GroupChatManager(groupchat=groupchat, llm_config=groq_config)

    all_participants = [agent1, agent2, executor, manager]
    for agent in [agent1, agent2, executor]:
        agent.register_reply(all_participants, display_message, position=0)

    with st.spinner("Agents are collaborating..."):
        try:
            executor.initiate_chat(manager, message=prompt)
        except Exception as e:
            progress_bar.empty()
            st.error(f"Simulation stopped: {e}")

    progress_bar.progress(1.0, text=f"Finished in {turn_counter['count']} turns!")
    st.success("Task complete!")

# Keep Plotly graphs visible after page interactions/downloads when not actively mid-run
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
