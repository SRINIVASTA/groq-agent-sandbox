import io
import os
import shutil
import time
import zipfile
import streamlit as st
from autogen import GroupChat, GroupChatManager
from agents import create_agents
from config import get_groq_config

st.set_page_config(page_title="Groq Multi-Agent Studio", page_icon="🤖", layout="wide")
st.title("🤖 Groq Multi-Agent Studio (MVP)")
st.caption("Configure two autonomous AI agents to collaborate, write Python scripts, and execute tasks in a live workspace.")

os.makedirs("workspace", exist_ok=True)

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
        options=["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
        index=0,
        help="120b is smartest; 20b is ultra-fast with higher free-tier throughput.",
    )
    pace_delay = st.slider(
        "Rate-Limit Pacing (sec/turn)",
        min_value=0,
        max_value=10,
        value=5,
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
        st.toast("Workspace cleared!")

    st.header("⚙️ 4. Run Settings")
    max_rounds = st.slider("Max Conversation Rounds", min_value=4, max_value=20, value=8)
    prompt = st.text_area("Task / Scenario Prompt", value=preset_data["prompt"], height=110)
    start_btn = st.button("🚀 Run Multi-Agent Task", type="primary", use_container_width=True)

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

    def display_message(recipient, messages, sender, config):
        last_msg = messages[-1]
        speaker = last_msg.get("name") or sender.name
        content = last_msg.get("content", "")

        turn_counter["count"] += 1
        progress_bar.progress(
            min(turn_counter["count"] / max_rounds, 1.0),
            text=f"Turn {turn_counter['count']} of {max_rounds} — {speaker} is active...",
        )

        if content:
            with st.chat_message(speaker, avatar=avatars.get(speaker, "🤖")):
                st.markdown(f"**{speaker}**")
                st.markdown(content)
            # Space out requests on LLM turns to stay within Groq free-tier TPM limits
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
            st.stop()

    progress_bar.progress(1.0, text=f"Finished in {turn_counter['count']} turns!")
    st.success("Task complete!")

# Always show current workspace files & download buttons at the bottom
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
