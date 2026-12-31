from autogen import AssistantAgent, UserProxyAgent

def create_agents(
    llm_config,
    agent1_name: str,
    agent1_role: str,
    agent2_name: str,
    agent2_role: str,
    allow_code_execution: bool = True,
):
    agent1 = AssistantAgent(
        name=agent1_name,
        system_message=(
            f"You are {agent1_name}. {agent1_role} "
            f"Speak ONLY as {agent1_name} in 2-3 short sentences—never write {agent2_name}'s dialogue. "
            f"CRITICAL: Put ALL Python code inside ```python fenced blocks (never raw un-fenced code) "
            f"so Executor automatically executes it and saves files to disk."
        ),
        llm_config=llm_config,
    )

    agent2 = AssistantAgent(
        name=agent2_name,
        system_message=(
            f"You are {agent2_name}. {agent2_role} "
            f"Speak ONLY as {agent2_name} in 2-3 short sentences—never write {agent1_name}'s dialogue. "
            f"CRITICAL: Put ALL Python code inside ```python fenced blocks (never raw un-fenced code) "
            f"so Executor automatically executes it and runs your verification tests."
        ),
        llm_config=llm_config,
    )

    code_config = (
        {"work_dir": "workspace", "use_docker": False}
        if allow_code_execution
        else False
    )

    executor = UserProxyAgent(
        name="Executor",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=5,
        code_execution_config=code_config,
    )

    return agent1, agent2, executor
