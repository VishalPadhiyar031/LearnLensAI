import os, json, traceback
import PyPDF2
import docx
from pptx import Presentation
import pandas as pd
from google import genai
from dotenv import load_dotenv
import time
from google.genai import errors
from django.conf import settings


load_dotenv()
# .env file me GEMINI_API_KEY hona chahiye
client = genai.Client(api_key=settings.GEMINI_API_KEY)
MODEL = "gemini-3.5-flash-lite"  # <-- tu yehi chahta tha, ab defined hai

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
]

def call_gemini(prompt):
    last_err = None
    for model_name in FALLBACK_MODELS:
        for _ in range(2):
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )
                return res.text
            except Exception as e:
                last_err = e
                if "503" in str(e) or "UNAVAILABLE" in str(e):
                    time.sleep(2)
                    continue
                break
    raise last_err


def extract_text_from_file(file_obj, file_path=None):
    """
    Supports all file formats: pdf, docx, doc, pptx, txt, csv, xlsx, xls, md
    Handles both cases: whether 1 argument or 2 arguments are passed from views.py
    """
    # Path nikalna
    if file_path and os.path.exists(file_path):
        real_path = file_path
    elif isinstance(file_obj, str) and os.path.exists(file_obj):
        real_path = file_obj
    else:
        real_path = getattr(file_obj, 'name', str(file_path or file_obj))

    real_path = str(real_path)
    ext = real_path.lower().split('.')[-1] if '.' in real_path else ''
    
    text = ""
    try:
        print(f"Extracting: {real_path} | ext: {ext}")

        if ext == 'pdf':
            reader = PyPDF2.PdfReader(open(real_path, 'rb'))
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"

        elif ext in ['docx', 'doc']:
            doc = docx.Document(real_path)
            text = "\n".join([p.text for p in doc.paragraphs])

        elif ext in ['pptx', 'ppt']:
            prs = Presentation(real_path)
            for slide in prs.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text += shape.text + "\n"

        elif ext in ['txt', 'md', 'py', 'js', 'html', 'css', 'json']:
            with open(real_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()

        elif ext == 'csv':
            df = pd.read_csv(real_path)
            text = df.to_string()

        elif ext in ['xlsx', 'xls']:
            df = pd.read_excel(real_path)
            text = df.to_string()

        else:
            # try as text
            with open(real_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()

    except Exception as e:
        print(f"EXTRACT ERROR for {real_path}: {e}")
        traceback.print_exc()
        return ""

    return text.strip()

def generate_summary(text):
    if not text or len(text.strip()) < 50:
        return "There is very little text in the file or it hasn't been extracted."
    try:
        print(f"Generating summary with {MODEL}...")
        resp = client.models.generate_content(
            model=MODEL,
            contents=f"""You are LearnLenseAI. Summarize this document in clean format:
            
            *OVERVIEW:* (4-5 lines)
            *Key Takeaways:* (5-7 bullet points)
            
            Document Text:
            {text[:15000]}"""
        )
        return resp.text
    except Exception as e:
        print(f"SUMMARY ERROR: {e}")
        return f"Summary failed: {e}"

def generate_quiz_from_summary(summary_text):
    try:
        prompt = f"""Create EXACTLY 10 MCQs from below summary. 
        Return ONLY raw JSON array, no markdown.
        Format: [{{"q":"Question?","opts":["A","B","C","D"],"ans":0,"exp":"Short explanation"}}]
        Summary: {summary_text[:5000]}"""
        
        res = client.models.generate_content(model=MODEL, contents=prompt)
        txt = res.text.replace("json","").replace("","").strip()
        txt = txt[txt.find('['):txt.rfind(']')+1]
        data = json.loads(txt)
        print(f"QUIZ GENERATED: {len(data)}")
        return data[:10]
    except Exception as e:
        print(f"QUIZ ERROR: {e}")
        return []

import json

def get_flashcards_from_ai(text):
    # call_gemini tera already utils.py me hai
    prompt = f"""
    Create 8 flashcards from this text.
    Return ONLY valid JSON array: [{{"front": "Term/Question", "back": "Definition/Answer"}}]
    Text: {text[:12000]}
    """
    raw = call_gemini(prompt)
    clean = raw.replace("json","").replace("","").strip()
    try:
        return json.loads(clean)
    except Exception as e:
        print("Flashcard JSON error:", e, clean[:200])
        return [{"front": "Error", "back": "Could not parse flashcards"}]

def get_keypoints_from_ai(txt):
    """Ye wala tujhe chahiye tha - flashcard jaisa hi"""
    prompt = f"""
    Extract 10 most important keypoints from this document.
    Return ONLY valid JSON array of strings like: ["point 1", "point 2"]
    Do not add numbering, just strings.
    Text: {txt[:10000]}
    """
    raw = call_gemini(prompt)
    clean = raw.replace("json","").replace("","").strip()
    try:
        return json.loads(clean)
    except:
        print(f"Keypoints JSON Parse Error: {clean}")
        lines = [l.strip("- *0123456789. ") for l in clean.split("\n") if len(l.strip()) > 15]
        return lines[:10]


def get_chat_reply_from_ai(file_text, question):
    """
    File's text + user's question -> Answer from Gemini
    """
    # File bahut bada hai toh 12000 chars tak hi bhejenge
    file_text = (file_text or "")[:12000]

    prompt = f"""You are a helpful study assistant.
Answer only from the content given in the file below.
If the answer is not in the file, say 'This is not in the file'.

IMPORTANT LANGUAGE RULE:
- Reply in the SAME language as the USER QUESTION.
- If user asks in English, reply in full English only.
- If user asks in Hindi, reply in Hindi only.
- If user asks in Hinglish (Hindi in English letters), reply in Hinglish only.
- Do NOT mix languages. Do NOT convert English question to Hinglish.
- Do NOT use ** or * or # in your answer.

FILE CONTENT:
{file_text}

USER QUESTION: {question}
"""

    return call_gemini(prompt)