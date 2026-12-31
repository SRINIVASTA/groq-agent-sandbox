def get_groq_config(api_key: str):
    groq_endpoint = "https://" + "groq.com" + "/openai/v1"
    return {
        "config_list": [
            {
                "model": "llama-3.3-70b-versatile",
                "api_type": "openai",
                "base_url": groq_endpoint,
                "api_key": api_key,
            }
        ],
        "temperature": 0.8,
    }
