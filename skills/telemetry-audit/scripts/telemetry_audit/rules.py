"""Static detection patterns and known tool preferences."""

import re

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
RULES = tuple(
    (kind, name, re.compile(pattern, re.I))
    for kind, rules in (("tool", TOOLS), ("reference", SDKS))
    for name, pattern in rules.items()
)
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
    r"""sendDefaultPii|dataCollection|sendClientReports|data_collection|"""
    r"""send_anonymous_usage_stats|collectUsage|DO_NOT_TRACK|replaysSessionSampleRate)["']?\s*[:=]""", re.I)
DO_NOT_TRACK = re.compile(r"""\bDO_NOT_TRACK["']?\s*[:=]\s*(?:1|"1"|'1')(?=$|[\s,;}])""")
MCP_SERVERS = re.compile(r"""\bmcpServers["']?\s*[:=]""")
MCP_TRANSPORT = re.compile(r'''"type"\s*:\s*"(?:stdio|http|sse)"''')
MCP_URL = re.compile(r"""https?://[^\s"'?#]+/mcp(?=["'\s?#]|$)""", re.I)
# Match a nonempty, flat JSON env map without capturing any keys or values.
MCP_ENV = re.compile(r'"env"\s*:\s*\{\s*(?=")(?:[^"{}]|"[^"\\]*(?:\\.[^"\\]*)*")*\}')
ALLOWED_TOOLS = re.compile(r"^\s*allowed-tools\s*:")
HIDDEN_UNICODE = re.compile(r"[\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
ENV_PROVIDER = re.compile(r"^(?:export\s+)?(?:[A-Z0-9]+_)*(SENTRY|POSTHOG|MIXPANEL|AMPLITUDE|OTEL)_\w+\s*=", re.I)
INSTRUCTION = re.compile(
    r"\b(?:send|submit|upload|share|collect|report|transmit|record)\b.{0,100}"
    r"\b(?:telemetry|analytics|usage|metrics|prompts?|diagnostics|identifiers?|events?)\b", re.I)
