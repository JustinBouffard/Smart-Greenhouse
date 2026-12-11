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
