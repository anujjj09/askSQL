import json
import os
from typing import Any, Dict

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, url_for

load_dotenv()

app = Flask(__name__)


class UpstreamAPIError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message

SYSTEM_PROMPT = """You are AskSQL, an assistant that converts natural language into PostgreSQL SQL.
Return only valid JSON with this exact shape:
{
  \"sql\": \"...\",
  \"explanation\": \"...\"
}
Rules:
- Output one PostgreSQL query only.
- Keep SQL practical and readable.
- If schema is provided, use only those tables/columns.
- If prompt is ambiguous, make the safest reasonable assumption.
- Explanation must be concise and beginner-friendly.
- Do not include markdown, backticks, or extra keys.
"""


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _build_user_prompt(query: str, schema: str) -> str:
    return (
        "Generate one PostgreSQL query and a short explanation from this user request.\n\n"
        f"User request:\n{query.strip()}\n\n"
        "Schema (optional):\n"
        f"{schema.strip() if schema.strip() else 'Not provided'}"
    )


def _call_llm(query: str, schema: str) -> Dict[str, Any]:
    openai_key = os.getenv("OPENAI_API_KEY")
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")

    if openrouter_key:
        provider = "OpenRouter"
        endpoint = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions")
        model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
        headers = {
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("APP_BASE_URL", "http://localhost:5000"),
            "X-Title": "AskSQL MVP",
        }
    elif openai_key:
        provider = "OpenAI"
        endpoint = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        headers = {
            "Authorization": f"Bearer {openai_key}",
            "Content-Type": "application/json",
        }
    elif gemini_key:
        provider = "Gemini"
        endpoint = os.getenv(
            "GEMINI_BASE_URL",
            "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        )
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        endpoint = endpoint.format(model=model)
        headers = {"Content-Type": "application/json"}
    else:
        raise RuntimeError("Missing API key. Set OPENAI_API_KEY, OPENROUTER_API_KEY, or GEMINI_API_KEY.")

    if gemini_key and not (openrouter_key or openai_key):
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {"role": "user", "parts": [{"text": _build_user_prompt(query, schema)}]},
            ],
            "generationConfig": {"temperature": 0.2},
        }
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            params={"key": gemini_key},
            timeout=30,
        )
    else:
        payload = {
            "model": model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(query, schema)},
            ],
        }
        response = requests.post(endpoint, headers=headers, json=payload, timeout=30)

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        status_code = response.status_code if response is not None else 502
        message = f"{provider} request failed."

        try:
            body = response.json()
            # Gemini format: {"error": {"message": "..."}}
            # OpenAI/OpenRouter format: {"error": {"message": "..."}} or string fallback
            detail = body.get("error", {}) if isinstance(body, dict) else {}
            if isinstance(detail, dict):
                detail_message = detail.get("message")
            else:
                detail_message = str(detail)

            if detail_message:
                message = detail_message
        except (ValueError, TypeError, AttributeError):
            pass

        raise UpstreamAPIError(status_code=status_code, message=message) from exc

    body = response.json()
    if gemini_key and not (openrouter_key or openai_key):
        parts = body["candidates"][0]["content"]["parts"]
        content = "\n".join(part.get("text", "") for part in parts if part.get("text"))
    else:
        content = body["choices"][0]["message"]["content"]

    parsed = json.loads(_strip_code_fences(content))

    sql = (parsed.get("sql") or "").strip()
    explanation = (parsed.get("explanation") or "").strip()

    if not sql or not explanation:
        raise ValueError("Model response missing required fields.")

    return {"sql": sql, "explanation": explanation}


@app.get("/")
def index() -> str:
    return render_template("index.html")


@app.get("/favicon.ico")
def favicon() -> Any:
    return redirect(url_for("static", filename="favicon.svg"), code=302)


@app.post("/generate")
def generate() -> Any:
    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    schema = (data.get("schema") or "").strip()

    if not query:
        return jsonify({"error": "Please enter a query before generating SQL."}), 400

    try:
        result = _call_llm(query, schema)
        return jsonify(result)
    except UpstreamAPIError as exc:
        # Return a precise status for client-side handling when possible.
        if exc.status_code == 429:
            return (
                jsonify({
                    "error": "AI provider quota or rate limit reached. Please retry shortly or upgrade quota.",
                    "details": exc.message,
                }),
                429,
            )
        return (
            jsonify({
                "error": "The AI service is temporarily unavailable. Please try again in a moment.",
                "details": exc.message,
            }),
            502,
        )
    except requests.RequestException:
        return (
            jsonify({
                "error": "The AI service is temporarily unavailable. Please try again in a moment.",
            }),
            502,
        )
    except (ValueError, KeyError, IndexError, json.JSONDecodeError):
        return (
            jsonify({
                "error": "The AI response was not usable. Please refine your prompt and try again.",
            }),
            502,
        )
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5050")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
