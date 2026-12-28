import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)
r = client.embeddings.create(model=os.environ["EMBED_MODEL"], input="eau potable")
print("OK, taille du vecteur :", len(r.data[0].embedding))
