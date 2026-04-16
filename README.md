# AskSQL MVP

AskSQL is a simple Flask + vanilla JS app that turns natural language into PostgreSQL-style SQL and explains the result in plain language.

## Features

- Natural language to SQL generation
- Optional schema context input
- SQL explanation in simple terms
- One-click copy button for SQL output
- Basic validation and API error handling

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Flask (Python)
- AI API: OpenAI, OpenRouter, or Gemini

## Setup

1. Create a virtual environment and activate it:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy env template and add one API key:

```bash
cp .env.example .env
```

Set one key in `.env`: `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, or `GEMINI_API_KEY`.

4. Run the app:

```bash
python app.py
```

5. Open in browser:

- http://localhost:5050

## API

### `POST /generate`

Request:

```json
{
  "query": "Get top 5 customers by revenue",
  "schema": "customers(id, name)\norders(id, customer_id, amount)"
}
```

Response:

```json
{
  "sql": "SELECT customer_id, SUM(amount) AS revenue FROM orders GROUP BY customer_id ORDER BY revenue DESC LIMIT 5;",
  "explanation": "This query groups orders by customer, calculates total revenue per customer, sorts by highest revenue, and returns the top 5."
}
```

## Deploy To Render

This repo is ready for Render using the included `render.yaml`.

1. Push this project to GitHub.
2. In Render, click **New +** -> **Blueprint**.
3. Connect your GitHub repo and select this project.
4. Render will detect `render.yaml` and create the web service.
5. In Render service environment variables, set at least one provider key:
   - `GEMINI_API_KEY` (recommended if you are using Gemini)
   - or `OPENAI_API_KEY`
   - or `OPENROUTER_API_KEY`
6. Set `APP_BASE_URL` to your Render app URL once deployed (for example `https://asksql-mvp.onrender.com`).
7. Deploy and open your Render URL.

### Notes

- Start command is `gunicorn app:app`.
- Render provides `PORT`; do not hardcode it in production.
- Keep `.env` out of git. This project includes `.gitignore` for that.
