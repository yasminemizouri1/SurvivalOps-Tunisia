import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # reads .env

client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

resp = client.chat.completions.create(
    model=os.environ["LLM_MODEL"],
    messages=[
        {
            "role": "user",
            "content": "Réponds en une phrase : pourquoi faut-il purifier l'eau en urgence ?",
        }
    ],
)

print(resp.choices[0].message.content)
print("Tokens:", resp.usage)
