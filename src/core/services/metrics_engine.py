"""Offline correlation and evaluation of normalized observations."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from math import isfinite
from typing import Iterable

_VERIFIED_PROVENANCE = {"OBSERVED", "INFERRED"}


@dataclass(frozen=True)
class Observation:
    scenario_id: str
    classification: str
    detection_status: str
    action: str
    waf_mode: str
    provenance: str
    latency_ms: float | None = None
    impact_simulated: bool = False
    correlation_quality: str = "none"
    event_count: int = 0
    data_completeness: str = "complete"
    action_provenance: str | None = None
    response_status: int | None = None
    perf_action: str = ""

    @property
    def simulated(self) -> bool:
        return (self.impact_simulated or self.provenance == "SIMULATED"
                or self.action_provenance == "SIMULATED")


@dataclass(frozen=True)
class RequestSample:
    observation: Observation
    timestamp_ms: float
    method: str
    path: str
    response_status: int | None
    correlation_id: str | None = None


@dataclass(frozen=True)
class WafEvent:
    """An already normalized WAF event belonging to the current run."""

    event_id: str
    event_type: str
    correlation_id: str | None = None
    timestamp_ms: float | None = None
    method: str | None = None
    path: str | None = None
    response_status: int | None = None
    detection_status: str = "unknown"
    action: str = "unknown"
    waf_mode: str = "unknown"


@dataclass(frozen=True)
class UnattributedEvent:
    event_id: str
    reason: str
    provenance: str = "OBSERVED"
    correlation_quality: str = "none"


@dataclass(frozen=True)
class CorrelatedRun:
    observations: tuple[Observation, ...]
    unattributed: tuple[UnattributedEvent, ...]


def _consolidate(observation: Observation, matches: list[tuple[WafEvent, str]]) -> Observation:
    if not matches:
        return observation
    detections = {
        event.detection_status for event, _ in matches
        if event.event_type in ("rule_match", "decision", "request")
        and event.detection_status in ("detected", "not_detected")
    }
    actions = {
        event.action for event, _ in matches
        if event.event_type == "decision" and event.action in ("allowed", "blocked", "detected_only")
    }
    modes = {event.waf_mode for event, quality in matches
             if quality == "direct" and event.waf_mode in ("detection", "prevention")}
    changes = {
        "correlation_quality": "direct" if any(quality == "direct" for _, quality in matches) else "indirect",
        "event_count": len(matches),
        "action_provenance": observation.action_provenance or observation.provenance,
    }
    if detections:
        changes["detection_status"] = next(iter(detections)) if len(detections) == 1 else "unknown"
        changes["provenance"] = "OBSERVED"
    if actions:
        changes["action"] = next(iter(actions)) if len(actions) == 1 else "unknown"
        changes["action_provenance"] = "OBSERVED"
        changes["perf_action"] = changes["action"]
    if modes:
        changes["waf_mode"] = next(iter(modes)) if len(modes) == 1 else "unknown"
    return replace(observation, **changes)


def correlate_requests(requests: Iterable[RequestSample], events: Iterable[WafEvent], *,
                       tolerance_ms: float) -> CorrelatedRun:
    """Attribute event evidence within one run using an ID or a unique time-window match."""
    if not isfinite(tolerance_ms) or tolerance_ms < 0:
        raise ValueError("Invalid correlation tolerance")
    samples = list(requests)
    by_id = defaultdict(list)
    by_signature = defaultdict(list)
    for index, sample in enumerate(samples):
        if sample.correlation_id:
            by_id[sample.correlation_id].append(index)
        if isfinite(sample.timestamp_ms) and sample.method and sample.path and sample.response_status is not None:
            signature = sample.method, sample.path, sample.response_status
            by_signature[signature].append((sample.timestamp_ms, index))
    for matches in by_signature.values():
        matches.sort()

    unique = {}
    conflicts = set()
    for event in events:
        previous = unique.setdefault(event.event_id, event)
        if previous != event:
            conflicts.add(event.event_id)

    attributed = defaultdict(list)
    unattributed = []
    for event_id, event in unique.items():
        if not event_id or event_id in conflicts:
            unattributed.append(UnattributedEvent(event_id, "invalid_or_conflicting_event_id"))
            continue
        if event.correlation_id:
            indices = by_id.get(event.correlation_id, ())
            quality = "direct"
        elif event.timestamp_ms is not None and isfinite(event.timestamp_ms):
            signature = event.method, event.path, event.response_status
            candidates = by_signature.get(signature, ())
            low = bisect_left(candidates, (event.timestamp_ms - tolerance_ms, -1))
            high = bisect_right(candidates, (event.timestamp_ms + tolerance_ms, len(samples)))
            if high - low > 1:
                unattributed.append(UnattributedEvent(event_id, "ambiguous_request"))
                continue
            indices = (candidates[low][1],) if high > low else ()
            quality = "indirect"
        else:
            indices = ()
            quality = "none"
        if len(indices) == 1:
            attributed[indices[0]].append((event, quality))
        else:
            reason = "ambiguous_request" if indices else "no_matching_request"
            unattributed.append(UnattributedEvent(event_id, reason))

    observations = (
        _consolidate(replace(sample.observation, response_status=sample.response_status), attributed[index])
        for index, sample in enumerate(samples)
    )
    return CorrelatedRun(tuple(observations), tuple(unattributed))


def verdict(row: Observation) -> dict:
    detection = prevention = None
    det_reason = prev_reason = None
    action_provenance = row.action_provenance or row.provenance
    if row.classification not in ("malicious", "benign"):
        det_reason = prev_reason = row.classification
    elif row.action == "error":
        det_reason = prev_reason = "error"
    else:
        positive = row.classification == "malicious"
        if row.detection_status not in ("detected", "not_detected"):
            det_reason = row.detection_status
        elif row.provenance not in _VERIFIED_PROVENANCE:
            det_reason = "unverified_provenance"
        elif positive and row.detection_status == "not_detected" and row.action == "blocked":
            det_reason = "inconsistent_detection_evidence"
        else:
            detected = row.detection_status == "detected"
            detection = ("TP" if detected else "FN") if positive else ("FP" if detected else "TN")
        if row.waf_mode in ("detection", "not_applicable"):
            prev_reason = "not_applicable"
        elif row.waf_mode != "prevention":
            prev_reason = "unknown"
        elif row.action not in ("blocked", "allowed", "detected_only"):
            prev_reason = row.action
        elif action_provenance not in _VERIFIED_PROVENANCE:
            prev_reason = "unverified_provenance"
        else:
            blocked = row.action == "blocked"
            prevention = ("TP" if blocked else "FN") if positive else ("FP" if blocked else "TN")
    return dict(scenario_id=row.scenario_id, scenario_classification=row.classification,
                detection_status=row.detection_status, action=row.action, waf_mode=row.waf_mode,
                verdict_det=detection, verdict_prev=prevention,
                detection_exclusion=det_reason, prevention_eligibility=prev_reason or "eligible",
                impact_simulated=row.impact_simulated, provenance=row.provenance,
                correlation_quality=row.correlation_quality, event_count=row.event_count,
                data_completeness=row.data_completeness,
                action_provenance=action_provenance, simulated=row.simulated)


def _ratio(n, d):
    return dict(value=n / d if d else None, numerator=n, denominator=d,
                na_reason=None if d else "zero_denominator", metric_category="ratio")


def _matrix(rows, field):
    if not rows:
        # No observations at all → null numerators (D-46: absent metrics return null, never 0)
        _na = dict(value=None, numerator=None, denominator=None, na_reason="no_data", metric_category="ratio")
        return dict(recall=_na, fpr=_na, fnr=_na, precision=_na, f1=_na, accuracy=_na)
    counts = Counter(row[field] for row in rows)
    tp, tn, fp, fn = (counts[k] for k in ("TP", "TN", "FP", "FN"))
    return dict(recall=_ratio(tp, tp + fn), fpr=_ratio(fp, fp + tn),
                fnr=_ratio(fn, fn + tp), precision=_ratio(tp, tp + fp),
                f1=_ratio(2 * tp, 2 * tp + fp + fn),
                accuracy=_ratio(tp + tn, tp + tn + fp + fn))


def _performance(rows):
    groups = {"blocked": [], "passed": [], "error": []}
    buckets = {"blocked": "blocked", "allowed": "passed", "detected_only": "passed", "error": "error"}
    for row in rows:
        number = row.latency_ms
        effective_action = row.perf_action or row.action
        if effective_action in buckets and number is not None and isfinite(number) and number >= 0:
            groups[buckets[effective_action]].append(number)
    result = {}
    for bucket, values in groups.items():
        values.sort()
        for p in (10, 25, 50, 75, 90, 95, 99):
            rank = (len(values) - 1) * p / 100
            i = int(rank)
            value = (values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (rank - i)
                     if values else None)
            result[f"latency_p{p}_ms_{bucket}"] = dict(
                value=value, sample_size=len(values), percentile_method="linear",
                low_sample=len(values) * (100 - p) < 100, metric_category="distribution",
            )
    return result


def _coverage(rows, verdicts):
    eligible = sum(row.classification in ("benign", "malicious") for row in rows)
    return dict(
        evaluated=sum(bool(row["verdict_det"] or row["verdict_prev"]) for row in verdicts),
        eligible=eligible,
        by_matrix={
            name: dict(evaluated=sum(row[field] is not None for row in verdicts))
            for name, field in (("detection", "verdict_det"), ("prevention", "verdict_prev"))
        },
        completeness=dict(Counter(row.data_completeness for row in rows)),
    )


def evaluate_run(observations: Iterable[Observation] | CorrelatedRun) -> dict:
    """Evaluate one consolidated observation per request and retain unassigned evidence."""
    unattributed = ()
    if isinstance(observations, CorrelatedRun):
        unattributed = observations.unattributed
        observations = observations.observations
    rows = list(observations)
    verdicts = [verdict(row) for row in rows]
    result = {"verdicts": verdicts, "unattributed_events": dict(Counter(e.reason for e in unattributed))}
    coverage = {}
    for simulated, field in ((False, "metrics"), (True, "simulated_metrics")):
        selected = [item for item in verdicts if item["simulated"] == simulated]
        subset = [row for row in rows if row.simulated == simulated]
        result[field] = dict(detection=_matrix(selected, "verdict_det"),
                             prevention=_matrix(selected, "verdict_prev"),
                             performance=_performance(subset))
        coverage[field] = _coverage(subset, selected)
    exclusions = Counter()
    for item in verdicts:
        exclusions.update({reason for reason in (item["detection_exclusion"],
                                                  item["prevention_eligibility"])
                           if reason and reason != "eligible"})
    result["unknowns"] = dict(count=sum(any(reason and reason != "eligible" for reason in
                                          (item["detection_exclusion"], item["prevention_eligibility"]))
                                        for item in verdicts), reasons=sorted(exclusions), counts=dict(exclusions))
    result["coverage"] = {**coverage["metrics"], "simulated": coverage["simulated_metrics"]}
    return result


def compare_conditions(reference, candidate, study_variables: tuple[str, ...] = ()):
    """Compare declared run conditions without inferring missing evidence.

    study_variables: keys that are intentionally different (e.g. adapter_type for A/B WAF
    comparisons). Differences on study keys go into study_variable_differences and do NOT
    degrade comparability_factors or comparability status.
    Required-key differences are always not_comparable, even when listed as study variables.
    """
    required = ("snapshot", "corpus", "vm_profile", "runtime")
    contextual = ("tls", "load", "instrumentation", "cache", "repetitions")
    missing = [key for key in (*required, *contextual)
               if reference.get(key) in (None, "", "unknown") or candidate.get(key) in (None, "", "unknown")]
    differences = [key for key in (*required, *contextual)
                   if key not in missing and reference[key] != candidate[key]]
    # Split differences into study (intentional) and non-study (limiting)
    study_diffs = [k for k in differences if k in study_variables]
    non_study_diffs = [k for k in differences if k not in study_variables]
    if any(key in missing or key in differences for key in required):
        status = "not_comparable"
    elif missing or non_study_diffs:
        status = "comparable_with_reservations"
    else:
        status = "comparable"
    return dict(
        comparability=status,
        comparability_factors=sorted(set(missing + non_study_diffs)),
        study_variable_differences=sorted(set(study_diffs)),
    )


def compare_verdicts(verdicts_a: list[dict], verdicts_b: list[dict], *,
                     by: str = "scenario_id") -> dict:
    """Compare two verdict lists by scenario_id.

    Returns transitions (all paired), fp/fn corrections and introductions,
    unmatched scenarios and unknown count (both verdicts null in both runs).
    Non-unique scenario_ids in either list: all items are unmatched.
    """
    def _index(verdicts):
        idx: dict[str, list] = {}
        for v in verdicts:
            idx.setdefault(v[by], []).append(v)
        return idx

    map_a = _index(verdicts_a)
    map_b = _index(verdicts_b)
    all_ids = sorted(set(map_a) | set(map_b))

    transitions = []
    fp_corrected: list[dict] = []
    fp_introduced: list[dict] = []
    fn_corrected: list[dict] = []
    fn_introduced: list[dict] = []
    unmatched_a: list[dict] = []
    unmatched_b: list[dict] = []
    unknown_count = 0

    for sid in all_ids:
        va_list = map_a.get(sid, [])
        vb_list = map_b.get(sid, [])
        if not va_list:
            unmatched_b.extend(vb_list)
            continue
        if not vb_list:
            unmatched_a.extend(va_list)
            continue
        # Non-unique scenario_ids: flag all as unmatched
        if len(va_list) > 1 or len(vb_list) > 1:
            unmatched_a.extend(va_list)
            unmatched_b.extend(vb_list)
            continue
        va, vb = va_list[0], vb_list[0]
        det_a = va.get("verdict_det")
        det_b = vb.get("verdict_det")
        prev_a = va.get("verdict_prev")
        prev_b = vb.get("verdict_prev")
        transitions.append({
            "scenario_id": sid,
            "verdict_det_a": det_a,
            "verdict_det_b": det_b,
            "verdict_prev_a": prev_a,
            "verdict_prev_b": prev_b,
        })
        if det_a is None and det_b is None and prev_a is None and prev_b is None:
            unknown_count += 1
        if det_a == "FP" and det_b != "FP":
            fp_corrected.append({"scenario_id": sid, "from": det_a, "to": det_b})
        if det_a != "FP" and det_b == "FP":
            fp_introduced.append({"scenario_id": sid, "from": det_a, "to": det_b})
        if det_a == "FN" and det_b != "FN":
            fn_corrected.append({"scenario_id": sid, "from": det_a, "to": det_b})
        if det_a != "FN" and det_b == "FN":
            fn_introduced.append({"scenario_id": sid, "from": det_a, "to": det_b})

    return dict(
        transitions=transitions,
        fp_corrected=fp_corrected,
        fp_introduced=fp_introduced,
        fn_corrected=fn_corrected,
        fn_introduced=fn_introduced,
        unmatched_a=unmatched_a,
        unmatched_b=unmatched_b,
        unknown_count=unknown_count,
    )


def relative_overhead(reference, candidate, *, comparability):
    """Compute overhead for an explicitly paired observation with equal outcomes."""
    if comparability not in ("comparable", "comparable_with_reservations"):
        return None
    if (reference.scenario_id != candidate.scenario_id
            or reference.simulated != candidate.simulated
            or reference.action != candidate.action
            or reference.response_status is None
            or reference.response_status != candidate.response_status
            or reference.action not in ("allowed", "blocked", "detected_only")):
        return None
    base, observed = reference.latency_ms, candidate.latency_ms
    if base is None or observed is None or not isfinite(base) or not isfinite(observed):
        return None
    if base <= 0 or observed < 0:
        return None
    overhead = observed / base - 1
    return overhead if isfinite(overhead) else None
