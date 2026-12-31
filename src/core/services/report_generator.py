"""Static exports from consolidated evaluation data."""
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
import json
from typing import Protocol

_SNAPSHOT_FIELDS = ("adapter_type", "adapter_version", "crs_version", "waf_image_digest",
                    "target_image_digest", "scenario_corpus_hash", "runtime_profile")
_RATIO_NAMES = ("recall", "fpr", "fnr", "precision", "f1", "accuracy")
_DISTRIBUTION_NAMES = tuple(
    f"latency_p{percentile}_ms_{action}"
    for action in ("blocked", "passed", "error") for percentile in (10, 25, 50, 75, 90, 95, 99)
)
_VERDICT_FIELDS = ("scenario_id", "scenario_classification", "detection_status", "action", "waf_mode",
                   "verdict_det", "verdict_prev", "detection_exclusion",
                   "prevention_eligibility", "impact_simulated", "provenance",
                   "action_provenance", "correlation_quality", "event_count", "data_completeness", "simulated")
_REPORT_CSS = (
    '<meta name="color-scheme" content="light">'
    '<style>body{font:1rem system-ui;max-width:70rem;margin:2rem auto;padding:0 1rem;'
    'background:#fff;color:#1a1a1a}'
    'table{border-collapse:collapse;max-width:100%;margin-bottom:1rem}'
    'td,th{padding:.35rem;border:1px solid #aaa;overflow-wrap:anywhere}'
    'th{text-align:left}.notice{border-left:.25rem solid #946000;padding-left:.6rem}'
    '.notice-info{border-left:.25rem solid #555;padding-left:.6rem;color:#555}</style>'
)


@dataclass(frozen=True)
class RunReportData:
    evaluation: dict
    snapshot: dict | None = None
    data_completeness: str = "unknown"
    comparability: str = "not_comparable"
    comparability_factors: tuple[str, ...] = ()
    synthetic: bool = True


class RunReportRepository(Protocol):
    def get_run_report(self, run_id: str) -> RunReportData: ...


def report_from_repository(repository: RunReportRepository, run_id: str) -> dict:
    data = repository.get_run_report(run_id)
    return build_report(run_id, data.evaluation, snapshot=data.snapshot,
                        data_completeness=data.data_completeness, comparability=data.comparability,
                        comparability_factors=data.comparability_factors,
                        synthetic=data.synthetic)


def _scalars(data, fields):
    return {key: data[key] for key in fields if key in data
            and isinstance(data[key], (str, int, float, bool, type(None)))}


def _metric_sections(data):
    ratio_fields = ("value", "numerator", "denominator", "na_reason", "metric_category")
    distribution_fields = ("value", "sample_size", "percentile_method", "low_sample", "metric_category")
    result = {}
    for kind in ("detection", "prevention", "performance"):
        metrics = data.get(kind, {})
        names, fields = ((_DISTRIBUTION_NAMES, distribution_fields) if kind == "performance"
                         else (_RATIO_NAMES, ratio_fields))
        result[kind] = {name: _scalars(metrics[name], fields) for name in names if name in metrics}
    return result


def _counts(data):
    return {k: v for k, v in data.items() if isinstance(k, str) and type(v) is int}


def _coverage(data):
    result = _scalars(data, ("evaluated", "eligible"))
    result["by_matrix"] = {
        name: _scalars(data.get("by_matrix", {}).get(name, {}), ("evaluated",))
        for name in ("detection", "prevention")
    }
    result["completeness"] = _counts(data.get("completeness", {}))
    return result


def build_report(run_id, evaluation, *, snapshot=None, data_completeness="unknown",
                 comparability="not_comparable", comparability_factors=(), generated_at=None,
                 synthetic=True):
    if data_completeness not in {"complete", "partial", "incomplete", "unknown"}:
        raise ValueError("Invalid data completeness")
    if comparability not in {"comparable", "comparable_with_reservations", "not_comparable"}:
        raise ValueError("Invalid comparability")
    snapshot = snapshot or {}
    unknowns = evaluation["unknowns"]
    coverage = evaluation["coverage"]
    return {
        "schema_version": "1.0", "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "run": {"id": run_id, "snapshot": {k: snapshot[k] for k in _SNAPSHOT_FIELDS
                                           if isinstance(snapshot.get(k), str)}},
        "data_completeness": data_completeness,
        "metrics": _metric_sections(evaluation["metrics"]),
        "simulated_metrics": _metric_sections(evaluation["simulated_metrics"]),
        "verdicts": [_scalars(row, _VERDICT_FIELDS) for row in evaluation["verdicts"]],
        "unknowns": {
            "count": unknowns["count"],
            "reasons": [reason for reason in unknowns["reasons"] if isinstance(reason, str)],
            "counts": _counts(unknowns.get("counts", {})),
        },
        "coverage": {**_coverage(coverage), "simulated": _coverage(coverage.get("simulated", {}))},
        "unattributed_events": _counts(evaluation.get("unattributed_events", {})),
        "comparability": comparability,
        "comparability_factors": [factor for factor in comparability_factors if isinstance(factor, str)],
        "simulated_data_note": (("Données synthétiques. " if synthetic else "")
                                + "Observations simulées et impacts simulés comptés séparément."),
        "_simulated": synthetic,
    }


def build_experiment_report(experiment_id, runs_data, *, comparisons=(), generated_at=None):
    """Build a schema 2.0 experiment report from per-run evaluation data.

    runs_data: list of dicts with keys:
        run_id, execution_path, adapter_type, evaluation, snapshot (dict|None),
        data_completeness
    comparisons: list of dicts with keys:
        run_id_a, run_id_b, execution_path_a, execution_path_b,
        comparability, comparability_factors, study_variable_differences
    """
    generated = generated_at or datetime.now(timezone.utc).isoformat()
    runs_section = []
    for rd in runs_data:
        snapshot = rd.get("snapshot") or {}
        evaluation = rd["evaluation"]
        coverage = evaluation["coverage"]
        unknowns = evaluation["unknowns"]
        runs_section.append({
            "run_id": rd["run_id"],
            "execution_path": rd.get("execution_path"),
            "adapter_type": rd.get("adapter_type"),
            "snapshot": {k: snapshot[k] for k in _SNAPSHOT_FIELDS if isinstance(snapshot.get(k), str)},
            "data_completeness": rd.get("data_completeness", "unknown"),
            "metrics": _metric_sections(evaluation["metrics"]),
            "simulated_metrics": _metric_sections(evaluation["simulated_metrics"]),
            "verdicts": [_scalars(row, _VERDICT_FIELDS) for row in evaluation["verdicts"]],
            "coverage": {**_coverage(coverage), "simulated": _coverage(coverage.get("simulated", {}))},
            "unknowns": {
                "count": unknowns["count"],
                "reasons": [r for r in unknowns["reasons"] if isinstance(r, str)],
                "counts": _counts(unknowns.get("counts", {})),
            },
            "unattributed_events": _counts(evaluation.get("unattributed_events", {})),
        })
    comparisons_section = [
        {k: v for k, v in cmp.items() if isinstance(k, str)}
        for cmp in comparisons
    ]
    return {
        "schema_version": "2.0",
        "generated_at": generated,
        "experiment_id": experiment_id,
        "runs": runs_section,
        "comparisons": comparisons_section,
    }


def render_experiment_html(report):
    exp_id = _safe(report.get("experiment_id", ""))
    runs = report.get("runs", [])
    comparisons = report.get("comparisons", [])
    sections = [
        f'<!doctype html><html lang="fr"><head><meta charset="utf-8">{_REPORT_CSS}'
        f'<title>Rapport expérience {exp_id}</title>'
        f'</head><body><h1>Expérience {exp_id}</h1>'
        f'<p>Généré : {_safe(report.get("generated_at",""))}</p>',
    ]
    for run in runs:
        path_label = _safe(run.get("execution_path") or run.get("run_id", ""))
        completeness = run.get("data_completeness", "unknown")
        _exp_labels = {"complete": "Complète", "partial": "Partielle",
                       "incomplete": "Incomplète", "unknown": "Indéterminée"}
        _exp_alerts = {"partial": "Données partielles : certaines métriques peuvent être sous-estimées."}
        _exp_notices = {"incomplete": "Données insuffisantes sur ce run.",
                        "unknown": "Collecte terminée, aucune perte constatée. L'exhaustivité ne peut être garantie."}
        warning = (f'<p class="notice">{_exp_alerts[completeness]}</p>'
                   if completeness in _exp_alerts else "")
        if completeness in _exp_notices:
            warning += f'<p class="notice-info">{_exp_notices[completeness]}</p>'
        sections.append(f'<h2>Run {path_label}</h2>')
        sections.append(warning)
        sections.append(_table(("Champ", "Valeur"), run.get("snapshot", {}).items()))
        sections.append('<h3>Métriques</h3>' + _metric_table(run["metrics"], simulated=False))
        verdict_rows = (
            (row["scenario_id"], row.get("scenario_classification"),
             row.get("verdict_det") or row.get("detection_exclusion"),
             row.get("verdict_prev") or row.get("prevention_eligibility"))
            for row in run["verdicts"] if not row.get("simulated")
        )
        sections.append('<h3>Verdicts</h3>' + _table(
            ("Scénario", "Classification", "Détection", "Prévention"), verdict_rows,
        ))
    if comparisons:
        sections.append('<h2>Comparaisons entre runs</h2>')
        cmp_rows = (
            (cmp.get("execution_path_a", cmp.get("run_id_a")),
             cmp.get("execution_path_b", cmp.get("run_id_b")),
             cmp.get("comparability"),
             ", ".join(cmp.get("comparability_factors", [])) or "—",
             ", ".join(cmp.get("study_variable_differences", [])) or "—")
            for cmp in comparisons
        )
        sections.append(_table(
            ("Run A", "Run B", "Comparabilité", "Facteurs limitants", "Variables volontaires"),
            cmp_rows,
        ))
    sections.append('</body></html>')
    return "".join(sections)


def render_json(report):
    return json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)


def _safe(value):
    # Render slashes as text entities so URLs remain plain text in the source.
    return escape(str(value), quote=True).replace("/", "&#47;")


def _table(headers, rows, *, simulated=False):
    attributes = ' data-simulated="true"' if simulated else ""
    head = "".join(f'<th scope="col">{_safe(item)}</th>' for item in headers)
    body = "".join("<tr>" + "".join(f"<td>{_safe(item)}</td>" for item in row) + "</tr>" for row in rows)
    return f"<table{attributes}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _metric_table(metrics, *, simulated):
    names = {"detection": "Détection", "prevention": "Prévention", "performance": "Performance"}
    rows = []
    for group, values in metrics.items():
        for label, metric in values.items():
            value = metric.get("value")
            if group == "performance":
                detail = f"n={metric.get('sample_size')} · {metric.get('percentile_method')}"
                if metric.get("low_sample"):
                    detail += " · échantillon faible"
            else:
                detail = f"{metric.get('numerator')} / {metric.get('denominator')}"
                if metric.get("na_reason"):
                    detail += f" · {metric['na_reason']}"
            rows.append((names[group], label, value if value is not None else "—", detail))
    return _table(("Domaine", "Indicateur", "Valeur", "Échantillon"), rows, simulated=simulated)


def render_html(report):
    run = report["run"]
    completeness = report["data_completeness"]
    comparability = report["comparability"]
    alerts = {
        "partial": "Données partielles : certaines métriques peuvent être sous-estimées.",
    }
    notices = {
        "incomplete": "Données insuffisantes sur ce run.",
        "unknown": "Collecte terminée, aucune perte constatée. L'exhaustivité ne peut être garantie.",
    }
    warning = f'<p class="notice">{alerts[completeness]}</p>' if completeness in alerts else ""
    if completeness in notices:
        warning += f'<p class="notice-info">{notices[completeness]}</p>'
    if comparability == "not_comparable":
        warning += '<p class="notice">Comparaison non fiable</p>'
    elif comparability == "comparable_with_reservations":
        warning += '<p class="notice">Comparaison avec réserves</p>'
    _completeness_labels = {
        "complete": "Complète", "partial": "Partielle",
        "incomplete": "Incomplète", "unknown": "Indéterminée",
    }
    factors = "".join(f"<li>{_safe(factor)}</li>" for factor in report["comparability_factors"])
    verdict_tables = []
    for simulated in (False, True):
        verdict_rows = (
            (row["scenario_id"], row.get("scenario_classification"),
             row.get("verdict_det") or row.get("detection_exclusion"),
             row.get("verdict_prev") or row.get("prevention_eligibility"),
             row.get("provenance"), row.get("correlation_quality"))
            for row in report["verdicts"] if row.get("simulated", row.get("impact_simulated", False)) == simulated
        )
        label = "Verdicts à partir d’observations simulées" if simulated else "Verdicts"
        verdict_tables.append(f"<h2>{label}</h2>" + _table(
            ("Scénario", "Classification", "Détection", "Prévention", "Provenance", "Corrélation"),
            verdict_rows, simulated=simulated,
        ))

    coverage = report["coverage"]
    coverage_rows = [(label, data.get("evaluated"), data.get("eligible"))
                     for label, data in (("Témoins", coverage), ("Impacts simulés", coverage["simulated"]))]
    body_tag = '<body data-simulated="true">' if report["_simulated"] else '<body>'
    return (
        f'<!doctype html><html lang="fr"><head><meta charset="utf-8">{_REPORT_CSS}'
        f'<title>Rapport WAF</title></head>{body_tag}'
        f'<h1>Run {_safe(run["id"])}</h1><p>{_safe(report["simulated_data_note"])}</p>'
        f'<p>Complétude : {_safe(_completeness_labels.get(completeness, completeness))}</p>'
        f'<p>Comparabilité : {_safe(comparability)}</p>'
        + warning + (f"<ul>{factors}</ul>" if factors else "")
        + '<h2>Snapshot</h2>' + _table(("Champ", "Valeur"), run["snapshot"].items())
        + '<h2>Métriques</h2>' + _metric_table(report["metrics"], simulated=False)
        + '<h2>Métriques des observations simulées</h2>' + _metric_table(report["simulated_metrics"], simulated=True)
        + "".join(verdict_tables)
        + '<h2>Couverture</h2>' + _table(("Groupe", "Évalués", "Éligibles"), coverage_rows)
        + '<h2>Exclusions</h2>' + _table(("Motif", "Nombre"), report["unknowns"]["counts"].items())
        + '<h2>Événements non attribués</h2>' + _table(
            ("Motif", "Nombre"), report["unattributed_events"].items(),
        )
        + '</body></html>'
    )
