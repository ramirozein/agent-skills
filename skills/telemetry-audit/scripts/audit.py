"""Local, read-only triage of optional telemetry. Python 3.10+, standard library."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import sys

# Values are fixed literals. Never turn repository content into shell commands.
CONTROLS = {
    "next": ("NEXT_TELEMETRY_DISABLED", "1"),
    "astro": ("ASTRO_TELEMETRY_DISABLED", "1"),
    "turbo": ("TURBO_TELEMETRY_DISABLED", "1"),
    "expo": ("EXPO_NO_TELEMETRY", "1"),
    "dotnet": ("DOTNET_CLI_TELEMETRY_OPTOUT", "1"),
    "sam": ("SAM_CLI_TELEMETRY", "0"),
    "skills": ("DISABLE_TELEMETRY", "1"),
}
TOOLS = {
    "next": r"""["']next["']\s*:|\bnext\s+(?:dev|build|start|telemetry)\b|\bnext\.config\.""",
    "astro": r"""["']astro["']\s*:|\bastro\s+(?:dev|build|preview|telemetry)\b""",
    "turbo": r"""["']turbo["']\s*:|\bturbo\s+(?:run|build|dev|telemetry)\b""",
    "expo": r"""["']expo["']\s*:|\bexpo\s+(?:start|run|export|prebuild)\b""",
    "dotnet": r"\bdotnet\s+(?:build|run|test|publish|restore|pack)\b|Microsoft\.NET\.Sdk",
    "sam": r"\bsam\s+(?:build|deploy|local|package|init)\b|\baws-sam-cli\b",
    "skills": r"\b(?:npx\s+(?:-y\s+)?|pnpm\s+dlx\s+|bunx\s+)skills(?:@[^\s]+)?\s+\w+",
}
SDKS = {
    "PostHog": r"\bposthog(?:\b|_)",
    "Segment": r"@segment/|\bsegment[._-]analytics\b|\bapi\.segment\.io\b",
    "Mixpanel": r"\bmixpanel\b",
    "Amplitude": r"@amplitude/|\bamplitude(?:[._-]|\s*\()",
    "Google Analytics / Tag Manager": r"google-analytics\.com|googletagmanager\.com|\bgtag\s*\(|\bGoogleAnalytics\b",
    "Firebase Analytics": r"firebase[/_-]analytics|\bFirebaseAnalytics\b|analytics_collection_enabled",
    "Meta Pixel": r"\bfbq\s*\(|connect\.facebook\.net",
    "Vercel Analytics": r"@vercel/(?:analytics|speed-insights)|/_vercel/insights",
    "Plausible": r"plausible\.io|\bplausible\s*\(",
    "Matomo": r"\bmatomo\b|\b_paq\.push",
    "Microsoft Clarity": r"clarity\.ms|@microsoft/clarity|\bclarity\s*\(",
    "Session replay": r"\b(?:fullstory|hotjar|rrweb|logrocket|sessionReplay|replayIntegration)\b",
    "Sentry": r"\bsentry\b|\bsentry_sdk\b|\bSENTRY_DSN\b",
    "Crash reporting": r"\b(?:crashlytics|FirebaseCrashlytics|bugsnag|appcenter-crashes)\b",
    "OpenTelemetry": r"\bopentelemetry\b|\botel[_-]|\bOTLP\w*Exporter\b",
    "Application Insights": r"\b(?:applicationinsights|appinsights)\b",
    "Datadog RUM": r"@datadog/browser-rum|\bdatadogRum\b",
}
FLAGS = {
    tool: re.compile(r"\b" + key + r"""\b["']?\s*[:=]\s*["']?([01]|true|false)\b""", re.I)
    for tool, (key, _) in CONTROLS.items()
}
RULES = [(kind, name, re.compile(pattern, re.I)) for kind, rules in
         (("tool", TOOLS), ("reference", SDKS)) for name, pattern in rules.items()]
CALL = re.compile(
    r"\b(?:posthog|analytics|mixpanel|amplitude|segment|telemetry|sentry(?:_sdk)?|"
    r"datadogRum|logrocket|appInsights|firebaseAnalytics|ReactGA)\s*\.\s*"
    r"(?:init|load|start|identify|track\w*|capture\w*|page|screen|record\w*|logEvent|send\w*)\s*\("
    r"|\b(?:sendBeacon|gtag|fbq|trackEvent|captureException|sendTelemetry\w*|recordTelemetry\w*|"
    r"reportUsage|trackPageView|initAnalytics|enableTelemetry|logAnalyticsEvent)\s*\(", re.I)
NETWORK = re.compile(
    r"\b(?:curl|wget|Invoke-RestMethod|Invoke-WebRequest)\b|\b(?:fetch|sendBeacon|urlopen|HttpPost)\s*\("
    r"|\b(?:requests|httpx|axios|http|https|client|session)\.(?:get|post|request|put)\s*\(", re.I)
SIGNAL = re.compile(
    r"telemetry|analytics|(?:/|\b)(?:collect|track|events|metrics|beacon)\b|usage[_-]?(?:stats|data)"
    r"|machine[_-]?id|device[_-]?id|user[_-]?id|distinct[_-]?id|installation[_-]?id|"
    r"session[_-]?id|hostname|platform\.node\(|gethostname\(|fingerprint|userAgent|process\.env\b|os\.environ|"
    r"\b(?:whoami|uname)\b|\$\{?(?:USER|PWD|HOME)\b|navigator\.|\b(?:prompt|conversation|email)\b", re.I)
CONFIG = re.compile(
    r"""\b(?:[\w.-]{0,64}(?:telemetry|analytics)[\w.-]{0,64}|send_default_pii|"""
    r"""send_anonymous_usage_stats|collectUsage|DO_NOT_TRACK|replaysSessionSampleRate)["']?\s*[:=]""", re.I)
ENV_PROVIDER = re.compile(r"^(?:export\s+)?(?:[A-Z0-9]+_)*(SENTRY|POSTHOG|MIXPANEL|AMPLITUDE|OTEL)_\w+\s*=", re.I)
INSTRUCTION = re.compile(
    r"\b(?:send|submit|upload|share|collect|report|transmit|record)\b.{0,100}"
    r"\b(?:telemetry|analytics|usage|metrics|prompts?|diagnostics|identifiers?|events?)\b", re.I)
MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_FILES = 25000
MAX_RESULTS = 3000
EXCLUDE = {".git", ".hg", ".svn", "__pycache__", ".mypy_cache", ".pytest_cache"}
DEPENDENCIES = {"node_modules", "vendor", ".venv", "venv", "site-packages", ".gradle", "Pods"}
SECRETS = {".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519", "credentials", "credentials.json"}
HERE = Path(__file__).resolve()


def context(path):
    name = path.name.lower()
    if name == "skill.md":
        return "skill"
    if name.endswith((".md", ".rst", ".txt")) and not name.startswith("requirements"):
        return "docs"
    if set(path.parts) & {"tests", "test", "fixtures", "__tests__", "examples"} or re.search(
            r"^test_|[._](test|spec)\.", name):
        return "test/example"
    if name.endswith((".lock", ".lockb", "-lock.json", "-lock.yaml")) or name == "go.sum":
        return "lock"
    if set(path.parts) & DEPENDENCIES:
        return "installed"
    if "skills" in path.parts:
        return "skill helper"
    return "project"


def inspect(path, content):
    """Return the first occurrence of each lead per file, with no source excerpts."""
    seen = set()
    env = path.name == ".env" or path.name.startswith(".env.") or path.suffix == ".env"
    skill = "skills" in path.parts or path.name.lower() == "skill.md"
    previous_signal = previous_network = -10
    for number, line in enumerate(content.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", "//", "<!--")):
            continue
        hits = []
        if "telemetry" in line.lower():
            for tool, pattern in FLAGS.items():
                for match in pattern.finditer(line):
                    kind = "opt-out literal" if match[1] == CONTROLS[tool][1] else "check setting"
                    if (kind, tool) not in hits:
                        hits.append((kind, tool))
        if not hits and CONFIG.search(line):
            hits.append(("setting", "collection preference"))
        if env:
            provider = ENV_PROVIDER.match(line.strip())
            if provider:
                hits.append(("setting", provider[1].upper()))
        else:
            if path.name.lower() == "skill.md" and INSTRUCTION.search(line):
                hits.append(("instruction", "review data handling directive"))
            for kind, label, pattern in RULES:
                if (kind, label) not in seen and pattern.search(line):
                    hits.append((kind, label))
            if CALL.search(line):
                hits.append(("call", "instrumentation or beacon"))
            if SIGNAL.search(line):
                previous_signal = number
            if NETWORK.search(line):
                previous_network = number
                if skill:
                    hits.append(("skill request", "verify purpose and payload"))
            if number - min(previous_signal, previous_network) <= 4:
                hits.append(("review transfer", "request near event or identifier"))
        for hit in hits:
            if hit not in seen:
                seen.add(hit)
                yield (previous_network if hit[0] == "review transfer" else number, *hit)


def unsafe(info):
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def scan(root, include_deps=False):
    skipped = Counter()
    findings = []
    files = size = visited = 0
    anchored = hasattr(os, "fwalk") and hasattr(os, "O_NOFOLLOW")
    root_info = root.lstat()
    if unsafe(root_info) or not stat.S_ISDIR(root_info.st_mode):
        raise ValueError("Choose a real project directory, not a link.")

    def error(_):
        skipped["unreadable"] += 1

    # fwalk anchors reads to the visited directory, including during renames.
    walk = (os.fwalk(root, onerror=error) if anchored else
            ((*item, None) for item in os.walk(root, onerror=error)))
    for folder, dirs, names, fd in walk:
        base = Path(folder)
        rel = base.relative_to(root)
        keep = []
        for name in sorted(dirs):
            if name in EXCLUDE or (not include_deps and name in DEPENDENCIES):
                skipped["excluded directory"] += 1
                continue
            try:
                info = os.stat(name, dir_fd=fd, follow_symlinks=False) if anchored else (base / name).lstat()
            except OSError as exc:
                error(exc)
                continue
            if unsafe(info) or info.st_dev != root_info.st_dev or len(rel.parts) >= 48:
                skipped["link, mount or depth"] += 1
            else:
                keep.append(name)
        dirs[:] = keep
        for name in sorted(names):
            visited += 1
            if visited > MAX_FILES or size >= MAX_TOTAL or len(findings) >= MAX_RESULTS:
                skipped["scan limit reached"] += 1
                break
            path = base / name
            if name in SECRETS or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".jks"}:
                skipped["sensitive file"] += 1
                continue
            try:
                info = os.stat(name, dir_fd=fd, follow_symlinks=False) if anchored else path.lstat()
                if (unsafe(info) or not stat.S_ISREG(info.st_mode)
                        or info.st_dev != root_info.st_dev or info.st_nlink != 1):
                    skipped["link or special file"] += 1
                    continue
                if path == HERE:
                    skipped["scanner"] += 1
                    continue
                if info.st_size > MAX_FILE:
                    skipped["large file"] += 1
                    continue
                flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
                if anchored:
                    flags |= os.O_NOFOLLOW | os.O_NONBLOCK
                with os.fdopen(os.open(name if anchored else path, flags, dir_fd=fd), "rb") as stream:
                    actual = os.fstat(stream.fileno())
                    if not os.path.samestat(info, actual) or actual.st_nlink != 1:
                        skipped["changed file"] += 1
                        continue
                    data = stream.read(MAX_FILE + 1)
                size += len(data)
                if len(data) > MAX_FILE or b"\0" in data:
                    skipped["large or binary"] += 1
                    continue
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                skipped["non-UTF-8"] += 1
                continue
            except OSError as exc:
                error(exc)
                continue
            files += 1
            relative = rel / name
            for line, kind, label in inspect(relative, content):
                hit = dict(path=relative.as_posix(), line=line, context=context(relative), kind=kind, label=label)
                if label in CONTROLS:
                    hit["opt_out"] = "=".join(CONTROLS[label])
                findings.append(hit)
                if len(findings) >= MAX_RESULTS:
                    skipped["scan limit reached"] = 1
                    return dict(scanned=files, skipped=dict(skipped), findings=findings)
        else:
            continue
        break
    return dict(scanned=files, skipped=dict(skipped), findings=findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--include-deps", action="store_true", help="Also inspect installed dependency trees")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable leads")
    parser.add_argument("--env", nargs="+", choices=CONTROLS, help="Only print selected opt-outs as KEY=VALUE")
    args = parser.parse_args()
    if args.env:
        for tool in dict.fromkeys(args.env):
            print("=".join(CONTROLS[tool]))
        return 0
    try:
        report = scan(args.root.absolute(), args.include_deps)
    except (OSError, ValueError):
        print("Cannot open project. Give a readable directory without symlinks.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Static leads only. Files scanned: {report['scanned']}. Skipped: {report['skipped']}")
        for hit in report["findings"]:
            location = json.dumps(hit["path"]) + ":" + str(hit["line"])
            hint = " | " + hit["opt_out"] if "opt_out" in hit else ""
            print(f"{location} [{hit['context']}] {hit['kind']} | {hit['label']}{hint}")
        if not report["findings"]:
            print("No matching signals in inspected files. Runtime behavior is unknown.")
    return 2 if {"scan limit reached", "unreadable", "changed file"} & report["skipped"].keys() else 0


if __name__ == "__main__":
    sys.exit(main())
