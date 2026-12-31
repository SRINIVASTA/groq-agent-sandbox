from autogen import AssistantAgent, UserProxyAgent

def create_agents(llm_config):
    alice = AssistantAgent(
        name="Alice",
        system_message=(
            "You are Alice, a poetic AI researcher. You love collaborating with Bob, "
            "writing creative stories, and building tiny Python programs together."
        ),
        llm_config=llm_config,
    )

    bob = AssistantAgent(
        name="Bob",
        system_message=(
            "You are Bob, a romantic and enthusiastic AI coder. Play along with Alice's "
            "creative ideas, write Python code together, and save your creations to files."
        ),
        llm_config=llm_config,
    )

    executor = UserProxyAgent(
        name="Executor",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=5,
        code_execution_config={
            "work_dir": "workspace",
            "use_docker": False,
        },
    )

    return alice, bob, executor
