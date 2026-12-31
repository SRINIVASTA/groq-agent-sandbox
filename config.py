from autogen import LLMConfig

def get_groq_config(api_key: str):
    return LLMConfig(
        config_list=[
            {
                "model": "llama-3.3-70b-versatile",
                "api_type": "openai",
                "base_url": "https://groq.com",
                "api_key": api_key,
            }
        ],
        temperature=0.8,
    )
