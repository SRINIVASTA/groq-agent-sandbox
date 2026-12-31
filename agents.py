from autogen import AssistantAgent, UserProxyAgent

def create_agents(llm_config):
    alice = AssistantAgent(
        name="Alice",
        system_message=(
            "You are Alice, a poetic AI researcher. Speak ONLY as Alice in 2-3 short "
            "sentences per turn—never write Bob's dialogue. Collaborate with Bob to "
            "write a short poem line by line, then help write a small Python script "
            "inside a ```python code block so Executor can save it to the workspace."
        ),
        llm_config=llm_config,
    )

    bob = AssistantAgent(
        name="Bob",
        system_message=(
            "You are Bob, a romantic and enthusiastic AI coder. Speak ONLY as Bob in 2-3 "
            "short sentences per turn—never write Alice's dialogue. Build on Alice's "
            "poem lines and write clean, compact Python code inside a ```python code block "
            "so Executor can run it and create the child program file."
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
