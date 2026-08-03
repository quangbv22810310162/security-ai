import argparse
import hashlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_BYTES = 5 * 1024 * 1024
SENSITIVE_FILE_PATTERNS = (
    re.compile(r"(^|/)\.env($|\.)", re.IGNORECASE),
    re.compile(r"service.?account.*\.json$", re.IGNORECASE),
    re.compile(r"credentials?.*\.json$", re.IGNORECASE),
    re.compile(r"\.(?:pem|key|p12|pfx)$", re.IGNORECASE)
)
CONTENT_PATTERNS = {
    "private-key": re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    ),
    "firebase-service-account": re.compile(
        r'"type"\s*:\s*"service_account"'
    ),
    "google-api-key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "openai-api-key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "groq-api-key": re.compile(r"\bgsk_[A-Za-z0-9_-]{20,}\b"),
    "github-token": re.compile(
        r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b"
    ),
    "telegram-bot-token": re.compile(
        r"\b\d{8,12}:[A-Za-z0-9_-]{25,}\b"
    ),
    "jwt": re.compile(
        r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\."
        r"[A-Za-z0-9_-]{10,}\b"
    )
}
GENERIC_SECRET_LITERAL = re.compile(
    r'''(?ix)
    \b(
        api[_-]?key|access[_-]?token|auth[_-]?secret|
        client[_-]?secret|private[_-]?key|bot[_-]?token|password
    )\b
    \s*(?:=|:)\s*[rubf]*["']([^"']{8,})["']
    '''
)
PLACEHOLDER_FRAGMENTS = {
    "change-me",
    "example",
    "fake",
    "invalid",
    "placeholder",
    "replace-",
    "sample",
    "test"
}


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    fingerprint: str
    commit: str = "working-tree"


def run_git(*arguments, check=True):
    return subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        capture_output=True,
        check=check
    )


def tracked_files(reference=None):
    if reference:
        output = run_git(
            "ls-tree",
            "-r",
            "--name-only",
            "-z",
            reference
        ).stdout
    else:
        output = run_git("ls-files", "-z").stdout

    return [
        item.decode("utf-8", errors="surrogateescape")
        for item in output.split(b"\0")
        if item
    ]


def file_bytes(path, reference=None):
    if reference:
        result = run_git("show", f"{reference}:{path}", check=False)
        return result.stdout if result.returncode == 0 else None

    try:
        return (ROOT / path).read_bytes()
    except OSError:
        return None


def scan_reference(reference=None):
    findings = []
    commit = reference[:12] if reference else "working-tree"

    for path in tracked_files(reference):
        normalized_path = path.replace("\\", "/")

        if normalized_path != ".env.example" and any(
            pattern.search(normalized_path)
            for pattern in SENSITIVE_FILE_PATTERNS
        ):
            findings.append(
                Finding(
                    "sensitive-file",
                    normalized_path,
                    1,
                    fingerprint(normalized_path),
                    commit
                )
            )

        data = file_bytes(path, reference)

        if (
            data is None
            or len(data) > MAX_FILE_BYTES
            or b"\0" in data[:8192]
        ):
            continue

        text = data.decode("utf-8", errors="ignore")

        for line_number, line in enumerate(text.splitlines(), 1):
            for rule, pattern in CONTENT_PATTERNS.items():
                for match in pattern.finditer(line):
                    findings.append(
                        Finding(
                            rule,
                            normalized_path,
                            line_number,
                            fingerprint(match.group(0)),
                            commit
                        )
                    )

            if reference or is_fixture_path(normalized_path):
                continue

            for match in GENERIC_SECRET_LITERAL.finditer(line):
                value = match.group(2).strip()

                if is_placeholder(value):
                    continue

                findings.append(
                    Finding(
                        "hardcoded-secret-literal",
                        normalized_path,
                        line_number,
                        fingerprint(value),
                        commit
                    )
                )

    return findings


def history_findings():
    commits = run_git("rev-list", "--all").stdout.decode("ascii").split()
    findings = []
    seen = set()

    for commit in commits:
        for finding in scan_reference(commit):
            key = (
                finding.rule,
                finding.path,
                finding.line,
                finding.fingerprint
            )

            if key in seen:
                continue

            seen.add(key)
            findings.append(finding)

    return findings


def fingerprint(value):
    return hashlib.sha256(
        str(value).encode("utf-8", errors="ignore")
    ).hexdigest()[:12]


def is_placeholder(value):
    lowered = value.lower()
    return any(fragment in lowered for fragment in PLACEHOLDER_FRAGMENTS)


def is_fixture_path(path):
    return path.startswith(("tests/", "docs/")) or path.endswith(
        ".example"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Scan tracked files for committed secrets."
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Also scan every reachable Git commit."
    )
    arguments = parser.parse_args()
    findings = scan_reference()

    if arguments.history:
        findings.extend(history_findings())

    unique_findings = sorted(
        set(findings),
        key=lambda item: (
            item.commit,
            item.path,
            item.line,
            item.rule
        )
    )

    if not unique_findings:
        print("Secret scan passed: no committed credentials detected.")
        return 0

    print(
        f"Secret scan failed with {len(unique_findings)} finding(s).",
        file=sys.stderr
    )

    for finding in unique_findings:
        print(
            " | ".join(
                [
                    finding.rule,
                    finding.commit,
                    finding.path,
                    str(finding.line),
                    f"sha256:{finding.fingerprint}"
                ]
            ),
            file=sys.stderr
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
