"""Web front end for the Monte Carlo financial planner.

    python -m planner.app                 # http://localhost:8002 on the Pi
    python -m planner.app --host 0.0.0.0  # also reachable from your phone/laptop
"""

from __future__ import annotations

import argparse
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .model import Scenario, run
from .storage import ScenarioStore

ROOT = Path(__file__).resolve().parent.parent
COMPARE_SEED = 2027  # same random paths for every scenario, so comparisons are fair


def create_app(data_dir: Path | None = None) -> Flask:
    app = Flask(__name__)
    store = ScenarioStore(data_dir or ROOT / "data")

    def error(message: str, status: int = 400):
        return jsonify({"error": message}), status

    @app.get("/")
    def index():
        return render_template("index.html", defaults=Scenario().to_dict())

    @app.post("/api/simulate")
    def simulate():
        try:
            scn = Scenario.from_dict(request.get_json(force=True))
        except (TypeError, ValueError) as exc:
            return error(str(exc))
        return jsonify(run(scn))

    @app.get("/api/scenarios")
    def list_scenarios():
        return jsonify(store.all())

    @app.post("/api/scenarios")
    def save_scenario():
        body = request.get_json(force=True) or {}
        try:
            scn = Scenario.from_dict(body)
            name = store.save(body.get("name", ""), scn.to_dict())
        except (TypeError, ValueError) as exc:
            return error(str(exc))
        return jsonify({"saved": name})

    @app.delete("/api/scenarios/<path:name>")
    def delete_scenario(name: str):
        if not store.delete(name):
            return error("No scenario with that name.", 404)
        return jsonify({"deleted": name})

    @app.post("/api/compare")
    def compare():
        names = (request.get_json(force=True) or {}).get("names", [])
        if not 1 <= len(names) <= 4:
            return error("Pick between one and four saved scenarios.")
        results = []
        for name in names:
            saved = store.get(name)
            if saved is None:
                return error(f"'{name}' isn't saved.", 404)
            scn = Scenario.from_dict({**saved, "seed": COMPARE_SEED})
            res = run(scn)
            results.append(
                {
                    "name": name,
                    "months": res["months"],
                    "median": res["nominal"]["p50"],
                    "median_real": res["real"]["p50"],
                    "summary": res["summary"],
                }
            )
        return jsonify(results)

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Monte Carlo financial planner")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    create_app().run(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
