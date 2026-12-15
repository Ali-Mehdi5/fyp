import json
import os
import re
from groq import Groq
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv(override=True)

class AIService:
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.groq_client = Groq(api_key=self.groq_api_key, timeout=90.0) if self.groq_api_key else None
        self.groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.gemini_client = genai.Client(api_key=self.gemini_api_key) if self.gemini_api_key else None
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    def _clean_and_parse(self, raw_text: str) -> dict:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.MULTILINE)
        
        obj_start = cleaned.find("{")
        arr_start = cleaned.find("[")
        
        if arr_start != -1 and (obj_start == -1 or arr_start < obj_start):
            arr_end = cleaned.rfind("]")
            data = json.loads(cleaned[arr_start:arr_end + 1])
        elif obj_start != -1:
            obj_end = cleaned.rfind("}")
            data = json.loads(cleaned[obj_start:obj_end + 1])
        else:
            data = json.loads(cleaned)

        if isinstance(data, list):
            return {"summary": "Generated workspace files successfully.", "files": data}
        return data

    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        history: list[dict] | None = None,
    ) -> dict:
        last_error = None
        prior_turns = []
        if history:
            for msg in history[:-1]:
                role = msg.get("role")
                content = (msg.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    prior_turns.append({"role": role, "content": content})

        if self.groq_client:
            for model_name in dict.fromkeys([self.groq_model, "llama-3.3-70b-versatile"]):
                try:
                    messages = []
                    if system_instruction:
                        messages.append({"role": "system", "content": system_instruction})
                    messages.extend(prior_turns)
                    messages.append({"role": "user", "content": prompt})

                    kwargs = {
                        "model": model_name,
                        "messages": messages,
                        "temperature": 0.2,
                        "max_tokens": 32768,
                    }
                    if "gpt-oss" in model_name:
                        kwargs["reasoning_effort"] = "low"

                    response = self.groq_client.chat.completions.create(**kwargs)
                    return self._clean_and_parse(response.choices[0].message.content)
                except Exception as e:
                    last_error = e
                    print(f"Groq ({model_name}) failed: {e}")

        if self.gemini_client:
            try:
                transcript = "\n".join(
                    f"{t['role'].upper()}: {t['content']}" for t in prior_turns
                )
                parts = [p for p in [system_instruction, transcript, f"USER: {prompt}"] if p]
                combined_prompt = "\n\n".join(parts)

                response = self.gemini_client.models.generate_content(
                    model=self.gemini_model,
                    contents=combined_prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        max_output_tokens=32768
                    )
                )
                if response and response.text:
                    return self._clean_and_parse(response.text)
            except Exception as e:
                last_error = e
                print(f"Gemini ({self.gemini_model}) failed: {e}")

        raise RuntimeError(f"AI Generation failed: {last_error}")

ai_service = AIService()