"""Read-only, project-scoped experiment costs. Never return raw receipts or worker state."""
import math
import re
from datetime import date, datetime, timezone
from urllib.parse import urlsplit

from . import inspection, receipts
from .jobs import declared_status
from .pipeline_status import observe, read_object
from .projects import discover, list_projects
from .safety import Error, cache_path, resolve_within


STAGES = ("training", "inference", "decoding", "other")
ACTIVE = {"queued", "allocated", "starting", "running", "cleanup"}
FINAL = {"completed", "failed", "cancelled"}
STATUS = ACTIVE | FINAL | {"unknown", "stopped"}
CURVE_KINDS = ("epoch_mean", "step")
MAX_CURVE_POINTS = 200
RUN_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}")
STALE_SECONDS = 600


def _number(value):
    if type(value) not in (int, float) or not 0 <= value <= 10**12 or not math.isfinite(value):
        raise ValueError("invalid nonnegative quantity")
    return value


def _signed_number(value):
    if type(value) not in (int, float) or not -10**12 <= value <= 10**12 or not math.isfinite(value):
        raise ValueError("invalid numeric value")
    return value


def _curve(value):
    if not isinstance(value, dict) or value.keys() - {"metric", "kind", "points"} or "points" not in value:
        raise ValueError("invalid curve")
    metric = value.get("metric", "loss")
    if not isinstance(metric, str) or not metric or len(metric) > 80 or not metric.isprintable():
        raise ValueError("invalid curve metric")
    kind = value.get("kind", "step")
    if kind not in CURVE_KINDS:
        raise ValueError("invalid curve kind")
    raw = value["points"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_CURVE_POINTS:
        raise ValueError("invalid curve points")
    points, prev = [], None
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("invalid curve point")
        step, loss = item
        if type(step) is not int or not 0 <= step <= 10**12 or (prev is not None and step <= prev):
            raise ValueError("curve steps must be strictly increasing integers")
        points.append([step, _signed_number(loss)])
        prev = step
    return dict(metric=metric, kind=kind, points=points)


def _prices(values):
    if not isinstance(values, dict) or values.keys() - set(STAGES):
        raise ValueError("invalid stages")
    return {k: v if v in ("reused", "n/a", None) else _number(v) for k, v in values.items()}


def _record(project, key, data):
    if (data.get("schema") != "rdash-cost/1" or not RUN_ID.fullmatch(key)
            or data.get("status") not in STATUS):
        raise ValueError("invalid experiment record")
    row = dict(project=project, id=key, date=date.fromisoformat(data["date"]).isoformat(),
               status=data["status"], estimated=_prices(data.get("estimated", {})),
               billed=_prices(data.get("billed", {})), alternate=_prices(data.get("alternate", {})))
    for name in ("title", "stage", "machine", "source", "note", "heartbeat", "elapsed"):
        if name not in data:
            continue
        value = data[name]
        if not isinstance(value, str) or not value or len(value) > 500 or not value.isprintable():
            raise ValueError("invalid text")
        row[name] = value
    if not row.get("title") or not row.get("source"):
        raise ValueError("a title and source are required")
    source = urlsplit(row["source"])
    if (source.query or source.username is not None or source.password is not None or
            (source.scheme and (source.scheme != "https" or not source.hostname))):
        raise ValueError("expected an unsigned receipt reference")
    for name in ("completed", "total", "budget_usd", "eta_seconds"):
        if name in data:
            row[name] = _number(data[name])
    if "curve" in data:
        row["curve"] = _curve(data["curve"])
    return row


def _freshness(row, now):
    row["active"] = row["status"] in ACTIVE
    if row["active"]:
        stamp = datetime.fromisoformat(row["heartbeat"].replace("Z", "+00:00")) if row.get("heartbeat") else None
        row["stale"] = not stamp or not stamp.tzinfo or not -60 <= (now - stamp).total_seconds() <= STALE_SECONDS


def _final(rows, pid, key):
    return rows.get((pid, key), {}).get("status") in FINAL


def read(settings):
    now = datetime.now(timezone.utc)
    projects = list_projects(settings)
    warnings, rows = [], {}
    for project in projects:
        pid = project["id"]
        for external in (False, True):
            try:
                root = (cache_path(settings, "run-costs", pid) if external else
                        resolve_within(settings.repo_root, "projects", pid, "runs", "costs"))
                paths = sorted(root.glob("*.json"))
            except (Error, OSError):
                warnings.append(f"{pid} · cannot read cost directory")
                continue
            for path in paths:
                try:
                    if external and _final(rows, pid, path.stem):
                        continue
                    data = read_object(resolve_within(root, path.name))
                    row = _record(pid, path.stem, data)
                    _freshness(row, now)
                    rows[pid, path.stem] = row
                except (Error, KeyError, OSError, ValueError, TypeError, RecursionError, OverflowError):
                    warnings.append(f"{pid} · ignored invalid cost record {path.name}")
    _mirrors(settings, projects, rows, now, warnings)
    for job in _scheduler(settings, projects, now, warnings):
        key = job["project"], job["id"]
        if _final(rows, *key):
            continue
        if key in rows:
            for field in ("status", "heartbeat", "stale", "active", "elapsed"):
                rows[key][field] = job[field]
        else:
            rows[key] = job
    return dict(as_of=now.isoformat(timespec="seconds"), warnings=warnings,
                projects=[dict(id=p["id"], label=p["label"]) for p in projects],
                runs=sorted(rows.values(), key=lambda r: r.get("date", ""), reverse=True))


def _mirrors(settings, projects, rows, now, warnings):
    try:
        config = cache_path(settings, "run-sources.json")
        if not config.exists():
            return
        sources = read_object(config)
    except (OSError, Error, ValueError, RecursionError):
        warnings.append("Pipeline source configuration is unavailable.")
        return
    for project in projects:
        pid = project["id"]
        mapping = sources.get(pid, {})
        if not isinstance(mapping, dict):
            warnings.append(f"{pid} · invalid source list")
            continue
        for key, directory in mapping.items():
            try:
                if _final(rows, pid, key):
                    continue
                if not RUN_ID.fullmatch(key):
                    raise ValueError("invalid run id")
                fields, costs = observe(directory, key)
                data = dict(schema="rdash-cost/1", title=key, source="Controller mirror",
                            date=fields.get("heartbeat", "")[:10])
                data.update(rows.get((pid, key), {}))
                if costs is not None:
                    data.update(costs)
                row = _record(pid, key, dict(data, **fields))
                _freshness(row, now)
                rows[pid, key] = row
            except (Error, KeyError, OSError, ValueError, TypeError, RecursionError, OverflowError):
                warnings.append(f"{pid} · no current observation for {key}")
                if (pid, key) in rows:
                    rows[pid, key]["stale"] = True


def _scheduler(settings, projects, now, warnings):
    """Query only configured hosts. A receipt or card links an ID, never proves it is running."""
    try:
        roots = receipts.launch_roots(settings)
    except (Error, OSError, ValueError):
        warnings.append("Cannot read scheduler configuration. Job coverage is incomplete.")
        return
    hosts = list(settings.ssh_hosts) + ([""] if "" in roots else [])
    if not hosts:
        return
    known = {}
    for project in projects:
        pid = project["id"]
        try:
            for r in receipts.load(settings, pid):
                known[r["host"], r["job"]] = (pid, r.get("step"), r.get("job_name") or r.get("card"))
            for ref in discover(settings, pid)[0]:
                path = resolve_within(settings.repo_root, "projects", pid, "cards", ref)
                with path.open("rb") as stream:
                    status = declared_status(stream.read(256 * 1024).decode("utf8", "replace"))
                if status["host_ok"]:
                    for job in status["jobs"]:
                        known.setdefault((status["host"] or settings.host_alias, job), (pid, None, ref))
        except (OSError, Error):
            warnings.append(f"{pid} · some job links are unavailable")
    for host in hosts:
        label = host or settings.host_alias or "local"
        jobs = {job: meta for (h, job), meta in known.items() if h == label}
        recent = inspection.json_lines(host, "recent", [receipts.default_since()], timeout=8)
        if recent is None:
            warnings.append(f"{label} · cannot read the recent queue. Job coverage is incomplete.")
        for r in recent or []:
            if r.get("state") not in inspection.ACTIVE or not re.fullmatch(r"[0-9]{1,12}(_.*)?", str(r.get("job"))):
                continue
            job = int(str(r["job"]).split("_")[0])
            if job not in jobs:
                project = receipts.guess_project(settings, roots.get(host, []), r)
                jobs[job] = (project, None, r.get("name"))
        if not jobs:
            continue
        states = inspection.cached(host, "jobs", list(jobs), timeout=8)
        if any(obs.get("stale") or obs.get("reason") == "host_unreachable" for obs in states.values()):
            warnings.append(f"{label} · scheduler status is unavailable. Previous observations may be stale.")
        for job, (pid, stage, name) in jobs.items():
            observation = states.get(job, {})
            tasks = observation.get("tasks", {})
            state = observation.get("reduced")
            if any(t.get("state") == "RUNNING" for t in tasks.values()):
                state = "RUNNING"
            if state not in inspection.ACTIVE:
                continue
            task = next(iter(tasks.values())) if len(tasks) == 1 else {}
            status = {"PENDING": "queued", "CONFIGURING": "starting"}.get(state, state.lower())
            yield dict(project=pid or "", id=f"{label}-{job}", title=name or task.get("name") or f"Job {job}",
                       machine=f"{label} · {job}", status=status, stage=stage or "Slurm", active=True,
                       elapsed=task.get("elapsed"), stale=bool(observation.get("stale")),
                       heartbeat=None if observation.get("stale") else now.isoformat(timespec="seconds"),
                       source=f"Slurm · {label} · {job}", scheduler=True, estimated={}, billed={}, alternate={})
