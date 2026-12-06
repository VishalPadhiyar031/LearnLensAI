import os
from dotenv import load_dotenv
from google import genai

# Force .env load from this folder
load_dotenv(dotenv_path=".env")

key = os.getenv("GEMINI_API_KEY")
print("KEY FOUND:", "YES" if key else "NO - .env nahi mila")

if not key:
    print("Error: .env me GEMINI_API_KEY nahi hai")
else:
    try:
        client = genai.Client(api_key=key)
        models = list(client.models.list())
        for m in models[:15]:
            print(m.name)
        print("\n--- AB TU gemini-3.8-flash use kar sakta hai ---")
    except Exception as e:
        print("CLIENT ERROR:", e)