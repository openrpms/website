#!/usr/bin/env python3
"""Extract the install page's commands and run them against stubs.

The page is the source. Release images are not public yet, so the page must
say so, and must not call the image public or send a visitor to the demo.
A shell block that can download must refuse a 404,
an empty list, and a body that is not a release list, and it must not
decompress. The Ruby blocks must exit nonzero when the broker refuses,
and they must disconnect on the way out.
"""

from __future__ import annotations

import html
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "install.html"

CODE_RE = re.compile(r"<pre\b[^>]*>\s*<code>(.*?)</code>\s*</pre>", re.DOTALL)
FORBIDDEN = re.compile(r"\bYakama\b|\bYNTH\b|White Swan|whiteswan", re.IGNORECASE)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def blocks() -> list[str]:
    text = PAGE.read_text()
    if FORBIDDEN.search(text):
        fail("install.html names a client or a facility")
    if "coming soon" in text.lower() or "unauthorized" in text.lower():
        fail("install.html promises or explains a withheld image; say plainly it is not public yet")
    # Release images are not public yet: the page says so, and claims no public pull or live demo.
    for notice in ("Release images are not public yet.", "The YottaDB image is not public yet."):
        if notice not in text:
            fail(f"install.html is missing the notice {notice!r}")
    for claim in ("The public image is", "No account or login is needed", "demo.openrpms.org", "Try the demo"):
        if claim in text:
            fail(f"install.html still says {claim!r}")
    found = [html.unescape(chunk).strip() for chunk in CODE_RE.findall(text)]
    if not found:
        fail("no code blocks on the install page")
    return found


def one(found: list[str], marker: str) -> str:
    matches = [block for block in found if marker in block]
    if len(matches) != 1:
        fail(f"expected one code block containing {marker!r}, found {len(matches)}")
    return matches[0]


def require_contains(block: str, snippet: str, label: str) -> None:
    if snippet not in block:
        fail(f"{label} is missing {snippet!r}")


STUB_CLIENT = r'''
module RpmsRpc
  class CiaClient
    def initialize(host:, port:)
      @host = host
      @port = port
    end

    def connect
      raise "connection refused #{@host}:#{@port}" if ENV["STUB_MODE"] == "connect"
    end

    def authenticate(_access, _verify)
      raise "sign-on refused" if ENV["STUB_MODE"] == "auth"
    end

    def call_rpc(name, *_params)
      case ENV["STUB_MODE"]
      when "empty"
        []
      when "malformed"
        ["not-a-row"]
      when "chart"
        raise "unexpected rpc #{name}" unless name == "ORWPT ID INFO"
        ["000009999^3260101^F^N^^^^ALPHA,AVERY"]
      when "chart-empty"
        [""]
      when "base"
        raise "unexpected rpc #{name}" unless name == "CIANBRPC DIALOG"
        ["The server has reported the following error:", "", "Hello, RPMS"]
      when "base-miss"
        ["no echo"]
      else
        raise "unexpected rpc #{name}" unless name == "ORWPT LIST ALL"
        [
          "990051^ALPHA,AVERY",
          "990001^ALPHA,CASEY",
          "990027^ANCHOR,JAMIE",
          "990050^ASHGROVE,SAM",
          "990028^BEACON,DREW",
        ]
      end
    end

    def disconnect
      File.write(ENV.fetch("STUB_DISCONNECT"), "disconnected")
    end
  end
end
'''

STUB_CURL = r'''#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
mode = os.environ.get("STUB_CURL", "404")
dump = None
out = None
url = None
i = 0
while i < len(args):
    a = args[i]
    if a == "-D" and i + 1 < len(args):
        dump = args[i + 1]
        i += 2
        continue
    if a == "-o" and i + 1 < len(args):
        out = args[i + 1]
        i += 2
        continue
    if a == "-O":
        out = "FROM_URL"
        i += 1
        continue
    if a.startswith("-"):
        i += 1
        continue
    url = a
    i += 1

def write_headers(text):
    if dump:
        open(dump, "w").write(text)

page = os.environ.get("STUB_PAGE", "")
if mode == "404":
    write_headers("HTTP/1.1 404 Not Found\n")
    sys.stderr.write("stub curl: 404\n")
    sys.exit(22)
if mode == "empty":
    write_headers("HTTP/1.1 200 OK\n")
    sys.stdout.write("[]")
    sys.exit(0)
if mode == "object":
    write_headers("HTTP/1.1 200 OK\n")
    sys.stdout.write('{"message":"Not Found"}')
    sys.exit(0)
if mode == "tag-then-fail":
    if url and "per_page" in url:
        write_headers("HTTP/1.1 200 OK\n")
        sys.stdout.write('[{"tag_name":"bcer-9.0-20261203-78e84d9-iris"}]')
        sys.exit(0)
    write_headers("HTTP/1.1 404 Not Found\n")
    sys.exit(22)
if mode == "checksum-mismatch":
    if url and "per_page" in url:
        write_headers("HTTP/1.1 200 OK\n")
        sys.stdout.write('[{"tag_name":"bcer-9.0-20261203-78e84d9-iris"}]')
        sys.exit(0)
    if out:
        open(out, "w").write("not-the-bytes\n")
    sys.exit(0)
if mode == "kids-pages":
    if url and "page=2" in url:
        write_headers("HTTP/1.1 200 OK\n")
        sys.stdout.write('[{"assets":[{"name":"bcer-LKR-1.0-3.kids","browser_download_url":"https://example.test/bcer-LKR-1.0-3.kids"}]}]')
        sys.exit(0)
    if url and "per_page" in url:
        write_headers('HTTP/1.1 200 OK\nLink: <https://example.test/releases?per_page=100&page=2>; rel="next"\n')
        sys.stdout.write('[{"assets":[{"name":"bcer-LKR-1.0-2.kids","browser_download_url":"https://example.test/bcer-LKR-1.0-2.kids"},{"name":"bcer-LKR-1.0-1.kids","browser_download_url":"https://example.test/bcer-LKR-1.0-1.kids"}]}]')
        sys.exit(0)
    if out == "FROM_URL" and url:
        name = url.rsplit("/", 1)[-1]
        open(name, "w").write("kids\n")
        sys.exit(0)
    sys.stderr.write("stub curl: unexpected %s\n" % url)
    sys.exit(22)
sys.stderr.write("stub curl: unknown mode %s\n" % mode)
sys.exit(22)
'''

GUNZIP_STUB = """#!/bin/sh
echo called >> "$GUNZIP_LOG"
exit 0
"""


def run_ruby(source: str, mode: str, extra: dict | None = None) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "rpms_rpc"
        lib.mkdir()
        (lib / "cia_client.rb").write_text(STUB_CLIENT)
        script = Path(tmp) / "script.rb"
        script.write_text(source + "\n")
        flag = Path(tmp) / "disconnected"
        env = os.environ.copy()
        env.update({
            "RUBYLIB": tmp,
            "STUB_MODE": mode,
            "STUB_DISCONNECT": str(flag),
            "RPMS_ACCESS_CODE": "PMD123",
            "RPMS_VERIFY_CODE": "PMD123!!",
            "RPMS_DFN": "990051",
        })
        if extra:
            env.update(extra)
        result = subprocess.run(
            ["ruby", str(script)],
            cwd=tmp,
            env=env,
            text=True,
            capture_output=True,
        )
        result.disconnected = flag.exists()  # type: ignore[attr-defined]
        return result


def expect_ruby(source: str, mode: str, ok: bool, success_text: str | None) -> None:
    result = run_ruby(source, mode)
    if ok and result.returncode != 0:
        fail(f"ruby mode {mode} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    if not ok and result.returncode == 0:
        fail(f"ruby mode {mode} exited 0\n{result.stdout}")
    if not result.disconnected:  # type: ignore[attr-defined]
        fail(f"ruby mode {mode} did not disconnect")
    if success_text and success_text not in result.stdout:
        fail(f"ruby mode {mode} did not print {success_text!r}\n{result.stdout}")
    if not ok and "EXPLICIT SUCCESS" in result.stdout:
        fail(f"ruby mode {mode} printed EXPLICIT SUCCESS on a failure")


def run_bash(source: str, mode: str) -> tuple[subprocess.CompletedProcess[str], bool]:
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        curl = bindir / "curl"
        curl.write_text(STUB_CURL)
        curl.chmod(curl.stat().st_mode | stat.S_IEXEC)
        gunzip = bindir / "gunzip"
        gunzip.write_text(GUNZIP_STUB)
        gunzip.chmod(gunzip.stat().st_mode | stat.S_IEXEC)
        log = Path(tmp) / "gunzip.log"
        env = os.environ.copy()
        env["PATH"] = f"{bindir}:{env.get('PATH', '')}"
        env["STUB_CURL"] = mode
        env["GUNZIP_LOG"] = str(log)
        # The kids stub follows its own Link header by rewriting STUB_PAGE.
        # The page script calls curl once per URL, so the stub decides from the URL.
        result = subprocess.run(
            ["bash", "-c", source],
            cwd=tmp,
            env=env,
            text=True,
            capture_output=True,
        )
        return result, log.exists()


def expect_bash_stops(source: str, mode: str) -> subprocess.CompletedProcess[str]:
    result, gunzipped = run_bash(source, mode)
    if result.returncode == 0:
        fail(f"bash mode {mode} exited 0\n{result.stdout}\n{result.stderr}")
    if gunzipped:
        fail(f"bash mode {mode} ran gunzip")
    return result


def main() -> None:
    if shutil.which("ruby") is None:
        fail("ruby is not on PATH")
    if shutil.which("jq") is None:
        fail("jq is not on PATH")
    if shutil.which("bash") is None:
        fail("bash is not on PATH")

    found = blocks()
    public = one(found, "docker pull ghcr.io/lakeraven/openrpms:latest")
    require_contains(public, "--pull=always", "public install")
    require_contains(public, "--platform linux/amd64", "public install")
    never = [block for block in found if "--pull=never" in block]
    if len(never) != 2:
        fail(f"expected two --pull=never blocks, found {len(never)}")
    if not any("@sha256:" in block for block in never):
        fail("no digest block")
    if not any("bcer-9.0-" in block and "--pull=never" in block for block in never):
        fail("no pinned-tag block")

    hello = one(found, "# hello.rb")
    chart = one(found, "# chart.rb")
    base = one(found, "# base-check.rb")
    iris = one(found, "No IRIS release is published")
    kids = one(found, "No LKR patches are published")

    for label, block in ("iris", iris), ("kids", kids):
        require_contains(block, "set -euo pipefail", label)
        require_contains(block, "curl -f", label)
    require_contains(kids, 'rel="next"', "kids pagination")
    require_contains(iris, "gunzip", "iris download")

    expect_ruby(hello, "ok", True, "EXPLICIT SUCCESS")
    expect_ruby(hello, "empty", False, None)
    expect_ruby(hello, "malformed", False, None)
    expect_ruby(hello, "auth", False, None)
    expect_ruby(hello, "connect", False, None)
    expect_ruby(chart, "chart", True, "ORWPT ID INFO")
    expect_ruby(chart, "chart-empty", False, None)
    expect_ruby(chart, "auth", False, None)
    expect_ruby(base, "base", True, "no sign-on and no patients")
    expect_ruby(base, "base-miss", False, None)
    expect_ruby(base, "connect", False, None)

    refused = expect_bash_stops(iris, "404")
    if "stub curl: 404" not in refused.stderr:
        fail(f"iris 404 did not fail in curl\n{refused.stderr}")
    expect_bash_stops(iris, "empty")
    expect_bash_stops(iris, "object")
    expect_bash_stops(iris, "tag-then-fail")
    mismatch = expect_bash_stops(iris, "checksum-mismatch")
    if "Release:" not in mismatch.stdout:
        fail("a bad checksum stopped before the tag was reported")

    kids_empty = expect_bash_stops(kids, "empty")
    if "No LKR patches are published" not in kids_empty.stderr and "No LKR patches are published" not in kids_empty.stdout:
        fail(f"empty kids list had no explanation\n{kids_empty.stdout}\n{kids_empty.stderr}")

    kids_ok, gunzipped = run_bash(kids, "kids-pages")
    if kids_ok.returncode != 0:
        fail(f"kids pagination exited {kids_ok.returncode}\n{kids_ok.stdout}\n{kids_ok.stderr}")
    if gunzipped:
        fail("kids pagination ran gunzip")
    for name in ("bcer-LKR-1.0-1.kids", "bcer-LKR-1.0-2.kids", "bcer-LKR-1.0-3.kids"):
        if name not in kids_ok.stdout:
            fail(f"kids pagination dropped {name}\n{kids_ok.stdout}")

    print("EXPLICIT SUCCESS: install page blocks")


if __name__ == "__main__":
    main()
