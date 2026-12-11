"""docker-compose.yml: nothing is reachable from outside this machine, and the
database pipeline runs in Docker as it does with make."""

from pathlib import Path

import yaml

COMPOSE = yaml.safe_load(
    (Path(__file__).parents[2] / "docker-compose.yml").read_text(encoding="utf-8")
)
SERVICES = COMPOSE["services"]


def test_every_published_port_is_bound_to_localhost():
    published = [
        (name, port) for name, service in SERVICES.items() for port in service.get("ports", [])
    ]
    assert published
    assert all(str(port).startswith("127.0.0.1:") for _, port in published), published


def test_db_service_imports_the_catalog_in_the_fetch_profile():
    db = SERVICES["db"]
    assert db["profiles"] == ["fetch"]
    assert db["command"][-1] == "lick_finder.integrations.catalog_import"


def test_database_browser_runs_only_in_the_tools_profile_and_read_only():
    browser = SERVICES["db-browser"]
    assert browser["profiles"] == ["tools"]
    assert "--read-only" in browser["command"]
    assert "${LICK_DATA_DIR:-/app/data}/lick_finder.db" in browser["command"]
