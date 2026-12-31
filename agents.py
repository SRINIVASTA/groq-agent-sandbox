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
            f"Speak ONLY as {agent1_name} in 2-4 concise sentences per turn—never write "
            f"{agent2_name}'s dialogue. Always wrap runnable Python code inside ```python "
            f"blocks, and if creating files, write Python code that saves them to disk "
            f"using open('filename', 'w')."
        ),
        llm_config=llm_config,
    )

    agent2 = AssistantAgent(
        name=agent2_name,
        system_message=(
            f"You are {agent2_name}. {agent2_role} "
            f"Speak ONLY as {agent2_name} in 2-4 concise sentences per turn—never write "
            f"{agent1_name}'s dialogue. Put runnable Python scripts inside ```python blocks."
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
