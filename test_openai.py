
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI()
model = os.getenv("OPENAI_MODEL", "gpt-6-luna")

response = client.responses.create(
    model=model,
    input="Reply with exactly: API connection successful.",
    max_output_tokens=100
)

print("Model:", response.model)
print("Response:", response.output_text)
print("Input Tokens:", response.usage.input_tokens)
print("Output Tokens:", response.usage.output_tokens)
print("Total Tokens:", response.usage.total_tokens)
