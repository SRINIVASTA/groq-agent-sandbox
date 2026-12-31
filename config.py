def get_groq_config(api_key: str, model_name: str = "openai/gpt-oss-120b"):
    dot = chr(46)
    host = "api" + dot + "groq" + dot + "com"
    groq_url = f"https://{host}/openai/v1"
    return {
        "config_list": [
            {
                "model": model_name,
                "base_url": groq_url,
                "api_key": api_key,
            }
        ],
        "temperature": 0.7,
    }
