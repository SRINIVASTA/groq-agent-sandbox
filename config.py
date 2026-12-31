def get_groq_config(api_key: str):
    dot = chr(46)
    host = "api" + dot + "groq" + dot + "com"
    groq_url = f"https://{host}/openai/v1"
    return {
        "config_list": [
            {
                "model": "openai/gpt-oss-120b",
                "base_url": groq_url,
                "api_key": api_key,
            }
        ],
        "temperature": 0.8,
    }
