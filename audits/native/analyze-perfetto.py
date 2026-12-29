"""Analyze real Perfetto data, failing closed if there is no target app CPU evidence."""
from collections import Counter
import json
import math
import sys
from pathlib import Path

APP_FILTER = "(p.name = 'ai.tayar.adaptive' OR p.name GLOB 'ai.tayar.adaptive:*')"
CPU_QUERY = f"""
SELECT count(*) AS samples, count(DISTINCT s.utid) AS threads,
       coalesce(sum(s.dur), 0) AS cpu_ns,
       coalesce(sum(CASE WHEN t.tid = p.pid THEN s.dur ELSE 0 END), 0) AS main_cpu_ns
FROM sched s JOIN thread t USING (utid) JOIN process p USING (upid)
WHERE {APP_FILTER} AND s.dur > 0
"""
# Unspecified/empty tags carry no classification evidence. Perfetto encodes
# multiple jank reasons on the same surface frame as comma-separated labels.
CLASSIFIED = "f.jank_type IS NOT NULL AND trim(f.jank_type) NOT IN ('', 'Unspecified')"
FRAME_QUERY = f"""
SELECT count(*) AS frames,
       coalesce(sum(CASE WHEN {CLASSIFIED} AND trim(f.jank_type) != 'None' THEN 1 ELSE 0 END), 0) AS flagged_frames,
       coalesce(sum(CASE WHEN {CLASSIFIED} THEN 1 ELSE 0 END), 0) AS classified_frames,
       coalesce(avg(f.dur), 0) AS mean_ns, coalesce(max(f.dur), 0) AS max_ns
FROM actual_frame_timeline_slice f JOIN process p USING (upid)
WHERE {APP_FILTER} AND f.dur > 0
"""
FRAME_REASONS_QUERY = f"""
SELECT f.jank_type, count(*) AS samples
FROM actual_frame_timeline_slice f JOIN process p USING (upid)
WHERE {APP_FILTER} AND f.dur > 0 AND {CLASSIFIED} AND trim(f.jank_type) != 'None'
GROUP BY f.jank_type
"""
DATA_LOSS_QUERY = "SELECT coalesce(sum(value), 0) AS data_loss FROM stats WHERE severity = 'data_loss' AND value > 0"


def one(tp, sql):
    rows = list(tp.query(sql))
    if len(rows) != 1:
        raise ValueError("Expected one aggregate row from Trace Processor")
    return rows[0]


def ms(ns):
    return round(ns / 1_000_000, 3)


def analyze(tp, scenario="synthetic clean login process launch"):
    bounds = one(tp, "SELECT trace_end() - trace_start() AS duration_ns")
    cpu = one(tp, CPU_QUERY)
    if bounds.duration_ns < 3_000_000_000 or cpu.samples <= 0 or cpu.cpu_ns <= 0:
        raise ValueError("Trace is empty, too short, or lacks target app CPU scheduling evidence")
    data_loss = one(tp, DATA_LOSS_QUERY).data_loss
    if data_loss != 0:
        raise ValueError(f"Trace reports a data-loss counter sum of {data_loss}; refusing incomplete performance evidence")
    frames = one(tp, FRAME_QUERY)
    if not (0 <= frames.flagged_frames <= frames.classified_frames <= frames.frames):
        raise ValueError("Inconsistent FrameTimeline aggregates")
    if any(not math.isfinite(value) for value in (frames.mean_ns, frames.max_ns, cpu.cpu_ns)):
        raise ValueError("Non-finite trace aggregate")
    reason_counts = Counter()
    grouped_samples = 0
    for group in tp.query(FRAME_REASONS_QUERY):
        reasons = {reason.strip() for reason in group.jank_type.split(",")}
        if group.samples <= 0 or not reasons or reasons & {"", "None", "Unspecified"}:
            raise ValueError("Invalid FrameTimeline reason group")
        grouped_samples += group.samples
        for reason in reasons:
            reason_counts[reason] += group.samples
    if grouped_samples != frames.flagged_frames:
        raise ValueError("FrameTimeline reason groups do not match flagged frame samples")
    classification_status = (
        "not_available" if frames.classified_frames == 0
        else "partial" if frames.classified_frames < frames.frames
        else "measured"
    )
    frame_report = (
        {"status": "measured", "surface_frame_samples": frames.frames,
         "classified_samples": frames.classified_frames,
         "flagged_jank_samples": frames.flagged_frames,
         "jank_classification_status": classification_status,
         "flagged_jank_fraction_of_classified": (
             round(frames.flagged_frames / frames.classified_frames, 4)
             if frames.classified_frames else None
         ),
         # Multiple reasons may apply to one frame; do not sum across types.
         "jank_reason_samples": dict(sorted(reason_counts.items())),
         "mean_sample_duration_ms": ms(frames.mean_ns), "maximum_sample_duration_ms": ms(frames.max_ns)}
        if frames.frames else {"status": "not_available", "surface_frame_samples": 0}
    )
    return {
        "status": "measured", "scenario": scenario,
        "trace_duration_ms": ms(bounds.duration_ns),
        "trace_data_loss_counter_sum": data_loss,
        "app_scheduler_slices": cpu.samples, "active_app_threads": cpu.threads,
        "app_cpu_ms": ms(cpu.cpu_ns), "main_thread_cpu_ms": ms(cpu.main_cpu_ns),
        "mean_core_equivalents": round(cpu.cpu_ns / bounds.duration_ns, 4),
        "frame_timeline": frame_report,
        "performance_acceptance": "not_evaluated_no_approved_budget",
    }


def main():
    from perfetto.trace_processor import TraceProcessor
    trace, output = map(Path, sys.argv[1:3])
    output.unlink(missing_ok=True)
    if not trace.is_file() or trace.stat().st_size == 0:
        raise ValueError("Missing trace")
    with TraceProcessor(trace=str(trace)) as tp:
        report = analyze(tp, sys.argv[3] if len(sys.argv) > 3 else "synthetic clean login process launch")
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
