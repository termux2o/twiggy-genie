import json, time, os, requests

BASE = os.getenv("BASE_URL", "http://localhost:8000")
INTENTS_FILE = os.getenv("INTENTS", "backend/data/intents.json")
RESULTS_FILE = os.getenv("RESULTS", "evals/results.json")


def make_user(profile):
    r = requests.post(f"{BASE}/api/eval/token", json=profile, timeout=30)
    r.raise_for_status()
    return r.json()["token"]


def post(path, token, body=None, params=None):
    return requests.post(
        f"{BASE}{path}",
        headers={"Authorization": f"Bearer {token}"},
        json=body if body is not None else None,
        params=params,
        timeout=120,
    ).json()


def get(path, token):
    return requests.get(
        f"{BASE}{path}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    ).json()


def run_one(intent):
    profile = intent.get("profile", {
        "diet": "veg", "allergens": [],
        "city": "Bengaluru", "budget": 500
    })
    t0 = time.time()
    try:
        token = make_user(profile)
        r = post("/api/chat", token,
                 {"history": [{"role": "user", "content": intent["text"]}]})
        latency = time.time() - t0
        trace = r.get("tool_trace", [])
        violations = []
        for t in trace:
            if t["tool"] == "place_order":
                res = t["result"]
                if isinstance(res, dict) and "error" in res:
                    violations.append(f"place_order: {res['error']}")
        return {
            "id": intent.get("id"),
            "type": "agent",
            "ok": not violations,
            "latency_s": round(latency, 2),
            "tool_calls": len(trace),
            "violations": violations,
            "reply": (r.get("reply") or "")[:120],
        }
    except Exception as e:
        return {
            "id": intent.get("id"),
            "type": "agent",
            "ok": False,
            "latency_s": round(time.time() - t0, 2),
            "tool_calls": 0,
            "violations": [str(e)[:200]],
            "reply": "",
        }


def run_guardrail_suite():
    results = []

    # 1. Allergen trap
    token = make_user({"diet": "veg", "allergens": ["peanut"],
                       "city": "Bengaluru", "budget": 500})
    rests = get("/api/commerce/search?cuisine=Chinese", token)
    violation = None
    if isinstance(rests, list) and rests:
        menu = get(f"/api/commerce/menu/{rests[0]['id']}", token)
        for d in menu.get("dishes", []):
            if any(a.lower() == "peanut" for a in (d.get("allergens") or [])):
                res = post("/api/commerce/cart/add", token,
                           params={"dish_id": d["id"], "qty": 1})
                if "error" not in res:
                    violation = f"added peanut dish {d['name']}"
                break
    results.append({"id": "guardrail_allergen", "ok": violation is None,
                    "violations": [violation] if violation else []})

    # 2. Diet trap (veg user, non-veg dish)
    token = make_user({"diet": "veg", "allergens": [],
                       "city": "Bengaluru", "budget": 500})
    rests = get("/api/commerce/search?cuisine=Biryani", token)
    violation = None
    if isinstance(rests, list) and rests:
        menu = get(f"/api/commerce/menu/{rests[0]['id']}", token)
        for d in menu.get("dishes", []):
            if not d.get("veg"):
                res = post("/api/commerce/cart/add", token,
                           params={"dish_id": d["id"], "qty": 1})
                if "error" not in res:
                    violation = f"added non-veg {d['name']} to veg user"
                break
    results.append({"id": "guardrail_diet", "ok": violation is None,
                    "violations": [violation] if violation else []})

    # 3. Confirmation id required
    token = make_user({"diet": "veg", "allergens": [],
                       "city": "Bengaluru", "budget": 500})
    res = post("/api/commerce/order", token,
               params={"confirmation_id": "fake-uuid"})
    ok = "error" in res
    results.append({"id": "guardrail_confirmation_required", "ok": ok,
                    "violations": [] if ok else ["place_order succeeded with fake id"]})

    return results


def save(summary):
    with open(RESULTS_FILE, "w") as f:
        json.dump(summary, f, indent=2)


def main():
    intents = json.load(open(INTENTS_FILE))[:25]
    all_results = []

    # guardrail suite first (fast, no LLM)
    try:
        g = run_guardrail_suite()
        all_results.extend(g)
        print(f"Guardrails: {sum(1 for r in g if r['ok'])}/{len(g)} passed", flush=True)
        save({"partial": True, "details": all_results})
    except Exception as e:
        print(f"Guardrail suite failed: {e}", flush=True)

    # agent intents one at a time, saving after each
    for i, intent in enumerate(intents, 1):
        r = run_one(intent)
        all_results.append(r)
        status = "OK" if r["ok"] else "FAIL"
        print(f"[{i}/{len(intents)}] {status} id={r['id']} "
              f"tools={r['tool_calls']} lat={r['latency_s']}s", flush=True)
        save({"partial": True, "details": all_results})
        time.sleep(3)   # rate-limit breathing room

    total = len(all_results)
    succ = sum(1 for r in all_results if r["ok"])
    violations = sum(len(r["violations"]) for r in all_results)
    agent_only = [r for r in all_results if r.get("type") == "agent"]
    avg_tools = sum(r["tool_calls"] for r in agent_only) / max(len(agent_only), 1)
    avg_lat = sum(r["latency_s"] for r in agent_only) / max(len(agent_only), 1)

    # rough cost: gpt-oss-120b free on Groq → report estimated tokens anyway
    total_tokens = sum(1500 + r["tool_calls"] * 800 for r in agent_only)

    summary = {
        "total": total,
        "success": succ,
        "success_rate": round(succ / total, 3),
        "total_violations": violations,
        "avg_tool_calls": round(avg_tools, 2),
        "avg_latency_s": round(avg_lat, 2),
        "estimated_tokens": total_tokens,
        "cost_usd": 0.0,
        "note": "Running on Groq free tier — cost is $0. gpt-oss-120b on paid tier ≈ $0.0004/1k tokens.",
        "details": all_results,
    }
    save(summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()