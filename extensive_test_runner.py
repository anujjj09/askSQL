import json
import socket
import statistics
import time
import urllib.error
import urllib.request

BASE = "http://localhost:5050"


def call(payload, timeout=20):
    req = urllib.request.Request(
        BASE + "/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode())
            return resp.status, body, round((time.time() - start) * 1000, 1)
    except urllib.error.HTTPError as err:
        try:
            body = json.loads(err.read().decode())
        except Exception:
            body = {"error": "non-json error"}
        return err.code, body, round((time.time() - start) * 1000, 1)
    except (socket.timeout, TimeoutError):
        return 0, {"error": "timeout"}, round((time.time() - start) * 1000, 1)
    except Exception as exc:
        return 0, {"error": str(exc)}, round((time.time() - start) * 1000, 1)


def home_status():
    try:
        with urllib.request.urlopen(BASE + "/", timeout=8) as resp:
            return resp.status
    except Exception:
        return 0


validation_payloads = [
    {"query": "", "schema": ""},
    {"query": "   ", "schema": "orders(id)"},
    {"schema": "orders(id)"},
]

prompt_cases = [
    (
        "Top revenue",
        "Get top 5 customers by revenue",
        "customers(id,name)\norders(id,customer_id,amount)",
    ),
    (
        "Monthly count",
        "Show number of orders per month in 2025",
        "orders(id,created_at)",
    ),
    (
        "Never ordered",
        "Find products that were never ordered",
        "products(id,name)\norder_items(order_id,product_id,quantity)",
    ),
    (
        "Recent high value",
        "List orders above 1000 from last 30 days sorted by latest first",
        "orders(id,amount,created_at)",
    ),
    (
        "No schema generic",
        "Get total sales by day for the last 7 days",
        "",
    ),
    (
        "Distinct",
        "List unique customer countries",
        "customers(id,country)",
    ),
    (
        "Retention",
        "Find customers who did not order in last 90 days",
        "customers(id,name)\norders(id,customer_id,created_at)",
    ),
    (
        "Status by month",
        "Count canceled orders by month in 2025",
        "orders(id,status,created_at)",
    ),
    (
        "AOV weekly",
        "Average order value per week for last 8 weeks",
        "orders(id,amount,created_at)",
    ),
    (
        "City rank",
        "Top 10 cities by customer count",
        "customers(id,city)",
    ),
    (
        "Ambiguous",
        "Show performance report",
        "",
    ),
    (
        "Typo tolerant",
        "Get top 5 custmers by reveneu",
        "customers(id,name)\norders(id,customer_id,amount)",
    ),
]


def run():
    val = []
    for payload in validation_payloads:
        status, body, latency = call(payload, timeout=8)
        val.append(
            {
                "status": status,
                "has_error": bool(body.get("error")),
                "latency_ms": latency,
            }
        )

    quality = []
    for name, query, schema in prompt_cases:
        status, body, latency = call({"query": query, "schema": schema}, timeout=22)
        sql = body.get("sql", "") if isinstance(body, dict) else ""
        explanation = body.get("explanation", "") if isinstance(body, dict) else ""
        ok = (
            status == 200
            and isinstance(sql, str)
            and sql.strip().upper().startswith(("SELECT", "WITH"))
            and isinstance(explanation, str)
            and len(explanation.strip()) > 15
        )
        quality.append(
            {
                "name": name,
                "status": status,
                "latency_ms": latency,
                "ok": ok,
                "sql": sql,
                "error": body.get("error") if isinstance(body, dict) else "unknown",
            }
        )

    burst = []
    for i in range(6):
        status, _, latency = call(
            {
                "query": f"List top {i + 1} customers by revenue",
                "schema": "customers(id,name)\norders(id,customer_id,amount)",
            },
            timeout=20,
        )
        burst.append({"status": status, "latency_ms": latency})

    latencies = [item["latency_ms"] for item in quality if item["status"] == 200]
    summary = {
        "home_status": home_status(),
        "validation_passed": sum(
            1 for item in val if item["status"] == 400 and item["has_error"]
        ),
        "validation_total": len(val),
        "prompt_passed": sum(1 for item in quality if item["ok"]),
        "prompt_total": len(quality),
        "prompt_pass_rate_pct": round(
            (sum(1 for item in quality if item["ok"]) / len(quality)) * 100, 1
        ),
        "prompt_latency_ms": {
            "min": min(latencies) if latencies else None,
            "median": round(statistics.median(latencies), 1) if latencies else None,
            "max": max(latencies) if latencies else None,
        },
        "burst_success": sum(1 for item in burst if item["status"] == 200),
        "burst_total": len(burst),
        "burst_latency_ms": {
            "min": min(item["latency_ms"] for item in burst),
            "median": round(statistics.median(item["latency_ms"] for item in burst), 1),
            "max": max(item["latency_ms"] for item in burst),
        },
        "failures": [
            {
                "name": item["name"],
                "status": item["status"],
                "error": item["error"],
            }
            for item in quality
            if not item["ok"]
        ],
        "samples": quality[:5],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run()
