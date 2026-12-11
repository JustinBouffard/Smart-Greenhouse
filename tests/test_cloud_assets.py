import json
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parents[1]


def test_glue_script_matches_standalone_cloudformation_copy():
    template = (ROOT / "greenhouse-stack.yaml").read_text()
    script = template.split("      Body: |\n", 1)[1].split("\n  GlueJob:", 1)[0]
    assert dedent(script).strip() == (ROOT / "cloud/curate_telemetry.py").read_text().strip()


def test_grafana_datasources_match_cloudformation_copy():
    template = (ROOT / "greenhouse-stack.yaml").read_text()
    datasource = template.split("<<EOF\n            apiVersion: 1", 1)[1]
    datasource = "            apiVersion: 1" + datasource.split("\n            EOF", 1)[0]
    expected = (ROOT / "cloud/grafana-datasources.yaml.template").read_text()
    assert dedent(datasource).strip() == expected.strip()


def test_grafana_dashboard_queries_live_and_curated_topics():
    dashboard = json.loads((ROOT / "cloud/greenhouse-dashboard.json").read_text())
    mqtt_topics = {
        target["topic"]
        for panel in dashboard["panels"]
        for target in panel.get("targets", [])
        if target.get("datasource", {}).get("type") == "grafana-mqtt-datasource"
    }
    assert mqtt_topics == {"greenHouse/device_01/realtime"}

    athena_targets = [
        target
        for panel in dashboard["panels"]
        for target in panel.get("targets", [])
        if target.get("datasource", {}).get("type") == "grafana-athena-datasource"
    ]
    assert len(athena_targets) == 3
    assert [target["format"] for target in athena_targets] == [0, 0, 1]

    provider = (ROOT / "cloud/grafana-dashboard-provider.yaml").read_text()
    assert "path: /var/lib/grafana/dashboards" in provider
