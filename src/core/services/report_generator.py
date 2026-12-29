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
    for action in ("blocked", "passed", "error") for percentile in (50, 95, 99)
)
_VERDICT_FIELDS = ("scenario_id", "scenario_classification", "detection_status", "action", "waf_mode",
                   "verdict_det", "verdict_prev", "detection_exclusion",
                   "prevention_eligibility", "impact_simulated", "provenance",
                   "action_provenance", "correlation_quality", "event_count", "data_completeness", "simulated")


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
        "partial": "Données partielles",
        "incomplete": "Données incomplètes",
        "unknown": "Complétude indéterminée",
    }
    warning = f'<p class="notice">{alerts[completeness]}</p>' if completeness in alerts else ""
    if comparability == "not_comparable":
        warning += '<p class="notice">Comparaison non fiable</p>'
    elif comparability == "comparable_with_reservations":
        warning += '<p class="notice">Comparaison avec réserves</p>'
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
        '<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Rapport WAF</title>'
        '<style>body{font:1rem system-ui;max-width:70rem;margin:2rem auto;padding:0 1rem}'
        'table{border-collapse:collapse;max-width:100%;margin-bottom:1rem}'
        'td,th{padding:.35rem;border:1px solid #ccc;overflow-wrap:anywhere}'
        'th{text-align:left}.notice{border-left:.25rem solid #946000;padding-left:.6rem}</style>'
        f'</head>{body_tag}'
        f'<h1>Run {_safe(run["id"])}</h1><p>{_safe(report["simulated_data_note"])}</p>'
        f'<p>Complétude : {_safe(completeness)}</p><p>Comparabilité : {_safe(comparability)}</p>'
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
