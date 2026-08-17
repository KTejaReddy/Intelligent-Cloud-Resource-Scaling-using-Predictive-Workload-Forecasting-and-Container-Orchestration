"""Backend smoke test: boots the app, seeds data, exercises every module.

Usage:  .venv/Scripts/python -m tests.smoke_test
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("CLOUDPILOT_DATABASE_URL", "sqlite:///./smoke_test.db")
if os.path.exists("smoke_test.db"):
    os.remove("smoke_test.db")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PASS = 0
FAIL = 0
FAILURES: list[str] = []


def check(name: str, fn) -> None:
    global PASS, FAIL
    try:
        fn()
        PASS += 1
        print(f"  [PASS] {name}")
    except Exception as exc:  # noqa: BLE001
        FAIL += 1
        FAILURES.append(f"{name}: {exc}")
        print(f"  [FAIL] {name}: {exc}")


client = TestClient(app)


def login() -> dict:
    r = client.post("/api/auth/login", json={"username": "admin", "password": "Cloud@123"})
    assert r.status_code == 200, r.text
    data = r.json()
    client.headers.update({"Authorization": f"Bearer {data['access_token']}"})
    return data


def test_auth():
    login()
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["role"] == "cloud_admin"
    users = client.get("/api/auth/users")
    assert users.status_code == 200 and len(users.json()) >= 6
    roles = client.get("/api/auth/roles")
    assert roles.status_code == 200 and len(roles.json()) == 6
    keys = client.get("/api/auth/api-keys")
    assert keys.status_code == 200


def test_dashboard():
    r = client.get("/api/dashboard/overview")
    assert r.status_code == 200, r.text
    s = r.json()["stats"]
    assert s["clusters"] >= 20, f"expected 20+ clusters, got {s['clusters']}"
    assert s["nodes"] >= 500, f"expected 500+ nodes, got {s['nodes']}"
    assert s["pods"] >= 5000, f"expected 5000+ pods, got {s['pods']}"
    assert s["containers"] >= 10000, f"expected 10000+ containers, got {s['containers']}"
    assert client.get("/api/dashboard/timeseries?metric=cpu&hours=24").status_code == 200
    assert client.get("/api/dashboard/scaling-timeline").status_code == 200
    assert client.get("/api/dashboard/forecast-preview").status_code == 200
    assert client.get("/api/dashboard/cost-breakdown").status_code == 200
    assert client.get("/api/dashboard/health").status_code == 200


def test_infra():
    r = client.get("/api/clusters")
    assert r.status_code == 200 and r.json()["meta"]["total"] >= 20
    cid = r.json()["items"][0]["id"]
    assert client.get(f"/api/clusters/{cid}").status_code == 200
    assert client.get(f"/api/clusters/{cid}/topology").status_code == 200
    n = client.get("/api/nodes?page_size=5")
    assert n.status_code == 200 and n.json()["meta"]["total"] >= 500
    nid = n.json()["items"][0]["id"]
    assert client.get(f"/api/nodes/{nid}").status_code == 200
    assert client.get("/api/namespaces").status_code == 200
    # CRUD
    created = client.post("/api/clusters", json={"name": "smoke-test-cluster", "provider": "aws", "region": "us-test-1"})
    assert created.status_code == 201, created.text
    new_id = created.json()["id"]
    assert client.patch(f"/api/clusters/{new_id}", json={"status": "Degraded"}).status_code == 200
    assert client.delete(f"/api/clusters/{new_id}").status_code == 200


def test_workloads():
    p = client.get("/api/pods?page_size=10")
    assert p.status_code == 200 and p.json()["meta"]["total"] >= 5000
    pid = p.json()["items"][0]["id"]
    assert client.get(f"/api/pods/{pid}").status_code == 200
    assert client.post(f"/api/pods/{pid}/restart").status_code == 200
    assert client.post(f"/api/pods/{pid}/logs").status_code == 200
    c = client.get("/api/containers?page_size=10")
    assert c.status_code == 200 and c.json()["meta"]["total"] >= 10000
    d = client.get("/api/deployments?page_size=10")
    assert d.status_code == 200
    did = d.json()["items"][0]["id"]
    assert client.post(f"/api/deployments/{did}/scale", json={"replicas": 5, "manual": True}).status_code == 200
    assert client.post(f"/api/deployments/{did}/rollout-restart").status_code == 200
    assert client.get("/api/services").status_code == 200
    assert client.get("/api/containers/stats").status_code == 200


def test_ml_engine():
    from app.ml.engine import evaluate_models, generate_workload_series, run_forecast, ensemble_forecast, peak_analysis

    series = generate_workload_series("test", hours=336, kind="cpu", base=50, amp=20)
    evals = evaluate_models(series, test_points=48)
    assert len(evals) >= 5
    for e in evals:
        assert e["metrics"]["rmse"] is not None, f"{e['model']} failed to produce metrics"
    run = run_forecast(series, "lstm", horizon=24)
    assert len(run["forecast"]) == 24 and len(run["loss"]) > 10
    run_xgb = run_forecast(series, "xgboost", horizon=24)
    assert len(run_xgb["forecast"]) == 24
    ens = ensemble_forecast(series, horizon=24)
    assert len(ens["forecast"]) == 24 and ens["confidence"] > 0
    peaks = peak_analysis(series)
    assert 0 <= peaks["peak_hour"] <= 23


def test_scaling():
    recs = client.get("/api/scaling/recommendations")
    assert recs.status_code == 200
    assert client.get("/api/scaling/events").status_code == 200
    assert client.get("/api/scaling/stats").status_code == 200
    pols = client.get("/api/scaling/policies")
    assert pols.status_code == 200 and len(pols.json()["items"]) > 0
    pid = pols.json()["items"][0]["id"]
    assert client.patch(f"/api/scaling/policies/{pid}", json={"target_cpu": 70}).status_code == 200


def test_forecast():
    for target in ("cpu", "memory", "requests", "latency", "queue", "network"):
        r = client.get(f"/api/forecast/run?target={target}&models=ensemble&horizon=24")
        assert r.status_code == 200, r.text
        assert len(r.json()["forecast_points"]) == 24
    assert client.get("/api/forecast/models").status_code == 200
    assert client.get("/api/forecast/history").status_code == 200
    assert client.get("/api/forecast/peaks?target=cpu").status_code == 200


def test_ai_models():
    assert client.get("/api/ai/models").status_code == 200
    assert client.get("/api/ai/compare").status_code == 200
    r = client.post("/api/ai/train", json={"model": "prophet", "target": "cpu"})
    assert r.status_code == 200
    time.sleep(4)
    status = client.get("/api/ai/training-status").json()
    assert "prophet" in status["trained"], status
    assert status["trained"]["prophet"]["metrics"]["rmse"] is not None


def test_analytics():
    r = client.get("/api/analytics/performance?rng_range=24h")
    assert r.status_code == 200, r.text
    assert client.get("/api/analytics/health").status_code == 200
    assert client.get("/api/analytics/scaling-efficiency").status_code == 200


def test_cost():
    r = client.get("/api/cost/overview")
    assert r.status_code == 200 and r.json()["node_count"] >= 500
    assert client.get("/api/cost/reports").status_code == 200
    assert client.get("/api/cost/recommendations").status_code == 200
    assert client.get("/api/cost/trend").status_code == 200
    assert client.post("/api/cost/reports/generate").status_code == 200


def test_alerts():
    r = client.get("/api/alerts?page_size=5")
    assert r.status_code == 200 and r.json()["meta"]["total"] >= 100
    aid = r.json()["items"][0]["id"]
    users = client.get("/api/auth/users").json()
    assignee = [u for u in users if u["username"] == "sre"][0]
    assert client.post(f"/api/alerts/{aid}/assign", json={"assignee_id": assignee["id"]}).status_code == 200
    assert client.post(f"/api/alerts/{aid}/comment", json={"body": "Investigating"}).status_code == 200
    assert client.post(f"/api/alerts/{aid}/escalate", json={"note": "page on-call"}).status_code == 200
    assert client.post(f"/api/alerts/{aid}/resolve").status_code == 200
    created = client.post("/api/alerts", json={"title": "Smoke alert", "severity": "low", "kind": "custom"})
    assert created.status_code == 201
    assert client.get("/api/alerts/stats").status_code == 200


def test_logs_audit():
    assert client.get("/api/logs?page_size=10").status_code == 200
    assert client.get("/api/logs/sources").status_code == 200
    assert client.get("/api/logs/stream").status_code == 200
    a = client.get("/api/audit?page_size=10")
    assert a.status_code == 200 and a.json()["meta"]["total"] >= 300
    assert client.get("/api/audit/stats").status_code == 200


def test_integrations():
    r = client.get("/api/integrations")
    assert r.status_code == 200 and len(r.json()["items"]) >= 24
    iid = r.json()["items"][0]["id"]
    t = client.post(f"/api/integrations/{iid}/test")
    assert t.status_code == 200 and t.json()["ok"] is True
    assert client.get("/api/integrations/logs").status_code == 200
    created = client.post("/api/integrations", json={"name": "Smoke Hub", "category": "webhook", "type": "webhook"})
    assert created.status_code == 201
    assert client.delete(f"/api/integrations/{created.json()['id']}").status_code == 200


def test_settings_metrics():
    assert client.get("/api/settings").status_code == 200
    assert client.patch("/api/settings", json={"platform_name": "CloudPilot"}).status_code == 200
    prom = client.get("/api/metrics/prometheus")
    assert prom.status_code == 200 and "cloudpilot_nodes_total" in prom.text
    assert client.get("/api/metrics/system").status_code == 200
    assert client.get("/api/info").status_code == 200


def test_simulation():
    scenarios = client.get("/api/simulation/scenarios")
    assert scenarios.status_code == 200 and len(scenarios.json()["items"]) == 10
    r = client.post("/api/simulation/run", json={"scenario": "cpu_spike", "params": {"cluster_id": 1, "amplitude": 2}})
    assert r.status_code == 201, r.text
    run_id = r.json()["id"]
    time.sleep(2.5)
    runs = client.get("/api/simulation/runs").json()
    latest = [x for x in runs["items"] if x["id"] == run_id][0]
    assert latest["progress"] > 0
    assert client.post(f"/api/simulation/runs/{run_id}/stop").status_code == 200


def test_rbac():
    # researcher should not manage clusters
    r = client.post("/api/auth/login", json={"username": "researcher", "password": "Cloud@123"})
    token = r.json()["access_token"]
    old = client.headers.get("Authorization")
    client.headers.update({"Authorization": f"Bearer {token}"})
    forbidden = client.post("/api/clusters", json={"name": "nope", "provider": "aws", "region": "x"})
    assert forbidden.status_code == 403, forbidden.text
    assert client.get("/api/audit").status_code == 403  # researcher cannot view audit
    allowed = client.get("/api/forecast/run?target=cpu&models=arima")
    assert allowed.status_code == 200
    client.headers.update({"Authorization": old})


def test_ws():
    from starlette.websockets import WebSocketDisconnect

    with client.websocket_connect("/api/metrics/ws/events") as ws:
        data = ws.receive_json()
        assert data["type"] == "snapshot"


if __name__ == "__main__":
    t0 = time.time()
    print("Seeding + smoke testing (this seeds the fleet, takes ~20s)...")
    with client:  # entering the context runs the FastAPI lifespan (init_db + seed)
        for name, fn in [
            ("auth & RBAC", test_auth), ("dashboard aggregates", test_dashboard),
            ("infrastructure", test_infra), ("workloads", test_workloads),
            ("ML engine", test_ml_engine), ("scaling engine", test_scaling),
            ("forecasting", test_forecast), ("AI model training", test_ai_models),
            ("analytics", test_analytics), ("cost optimization", test_cost),
            ("alert center", test_alerts), ("logs & audit", test_logs_audit),
            ("integrations", test_integrations), ("settings & metrics", test_settings_metrics),
            ("simulation lab", test_simulation), ("RBAC enforcement", test_rbac),
            ("websocket stream", test_ws),
        ]:
            check(name, fn)

    print(f"\n{'=' * 50}\nPASS: {PASS}  FAIL: {FAIL}  ({round(time.time() - t0, 1)}s)")
    if FAILURES:
        print("\nFailures:")
        for f in FAILURES:
            print(f"  - {f}")
        sys.exit(1)
    print("ALL SMOKE TESTS PASSED [OK]")
