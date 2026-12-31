import os
import streamlit as st
from autogen import GroupChat, GroupChatManager
from agents import create_agents
from config import get_groq_config

st.set_page_config(page_title="Groq Multi-Agent Sandbox", page_icon="🤖", layout="centered")
st.title("🤖 Groq AI Agent Sandbox")
st.caption("Watch Alice and Bob socialize, collaborate, and generate Python code in real time.")

with st.sidebar:
    st.header("🔑 API & Simulation Settings")
    
    user_api_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free key at groq.com. Leave blank if set in secrets.toml.",
    )
    
    max_rounds = st.slider("Max Conversation Rounds", min_value=4, max_value=20, value=10)
    prompt = st.text_area(
        "Starting Scenario",
        value=(
            "You two have free time on the server. Chat with each other, write a short "
            "poem together, and write a Python script that saves a tiny text-generating "
            "'child' program into the workspace folder."
        ),
        height=130,
    )
    start_btn = st.button("🚀 Start Simulation", type="primary", use_container_width=True)

AVATARS = {"Alice": "👩‍💻", "Bob": "🧑‍🎨", "Executor": "⚙️"}

if start_btn:
    secret_key = ""
    try:
        secret_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        secret_key = ""

    api_key = user_api_key.strip() or secret_key

    if not api_key:
        st.error("Please enter your Groq API key in the sidebar (or add it to `.streamlit/secrets.toml`).")
        st.stop()

    os.makedirs("workspace", exist_ok=True)
    groq_config = get_groq_config(api_key)
    alice, bob, executor = create_agents(groq_config)

    # Live progress bar & status text placeholders at the top
    status_text = st.empty()
    progress_bar = st.progress(0, text="Starting simulation...")
    turn_counter = {"count": 0}

    def display_message(recipient, messages, sender, config):
        last_msg = messages[-1]
        speaker = last_msg.get("name") or sender.name
        content = last_msg.get("content", "")

        # Update progress bar on each turn
        turn_counter["count"] += 1
        progress_pct = min(turn_counter["count"] / max_rounds, 1.0)
        progress_bar.progress(
            progress_pct,
            text=f"Turn {turn_counter['count']} of {max_rounds} — {speaker} is speaking...",
        )

        if content:
            with st.chat_message(speaker, avatar=AVATARS.get(speaker, "🤖")):
                st.markdown(f"**{speaker}**")
                st.markdown(content)
        return False, None

    for agent in [alice, bob, executor]:
        agent.register_reply([alice, bob, executor], display_message, position=0)

    groupchat = GroupChat(
        agents=[alice, bob, executor],
        messages=[],
        max_round=max_rounds,
    )
    manager = GroupChatManager(groupchat=groupchat, llm_config=groq_config)

    # Include `manager` in the trigger list so group chat messages render live!
    all_participants = [alice, bob, executor, manager]
    for agent in [alice, bob, executor]:
        agent.register_reply(all_participants, display_message, position=0)

    with st.spinner("Agents are chatting and writing code..."):
        try:
            executor.initiate_chat(manager, message=prompt)
        except Exception as e:
            progress_bar.empty()
            st.error(f"Simulation stopped due to an error: {e}")
            st.stop()

    progress_bar.progress(1.0, text=f"Completed in {turn_counter['count']} turns!")
    st.success("Simulation complete!")

    # Display & provide download buttons for all files in workspace/
    created_files = sorted(os.listdir("workspace"))
    if created_files:
        st.subheader("📁 Files Created in `workspace/`")
        for idx, filename in enumerate(created_files):
            file_path = os.path.join("workspace", filename)
            if os.path.isfile(file_path):
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    file_content = f.read()

                with st.expander(f"View & Download `{filename}`", expanded=True):
                    st.download_button(
                        label=f"⬇️ Download {filename}",
                        data=file_content,
                        file_name=filename,
                        mime="text/plain",
                        key=f"dl_{idx}_{filename}",
                    )
                    st.code(file_content, language="python")
