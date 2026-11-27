"""편집실 서버 — 작업 폴더를 브라우저로 열고, 코멘트를 파일로 읽고 쓴다.

파이썬 표준 라이브러리만 씁니다(따로 설치할 것 없음).

    python studio_server.py                      # 지금 폴더(작업 폴더)를 연다
    python studio_server.py --root D:/shorts-studio
    python studio_server.py --root . --port 8800 --open

열리는 주소
    http://127.0.0.1:<포트>/                      편집실 화면(templates/studio.html)
    http://127.0.0.1:<포트>/projects/<p>/...      작업 폴더의 파일 그대로

API
    GET  /api/projects                     projects/ 아래 프로젝트 목록과 열 수 있는 파일
    GET  /api/comments?project=<p>         projects/<p>/comments.json 읽기(없으면 [])
    POST /api/comments?project=<p>         본문(JSON 목록)을 projects/<p>/comments.json 에 저장

코멘트 형식
    [{"t": 12.3, "text": "…", "done": false, "created": "2026-01-01T10:00:00"}]
    (고친 뒤 Claude 가 "reply": "무엇을 고쳤는지" 를 덧붙여도 된다 — 편집실에 같이 보인다)

이 서버는 내 컴퓨터(127.0.0.1)에서만 열립니다. 다른 컴퓨터에서는 접속할 수 없습니다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import threading
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:  # Windows 콘솔에서 한글이 깨지지 않게
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

SKILL_DIR = Path(__file__).resolve().parent.parent
STUDIO_HTML = SKILL_DIR / "templates" / "studio.html"

HTML_EXT = {".html", ".htm"}
VIDEO_EXT = {".mp4", ".webm", ".mov", ".m4v"}
MAX_BODY = 2 * 1024 * 1024  # 코멘트 파일은 이보다 클 일이 없다
_lock = threading.Lock()


def project_dir(root: Path, name: str) -> Path | None:
    """프로젝트 이름을 폴더로 바꾼다. 폴더 밖으로 나가는 이름은 막는다."""
    if not name or name in {".", ".."} or any(c in name for c in '/\\:*?"<>|'):
        return None
    base = (root / "projects").resolve()
    p = (base / name).resolve()
    if p.parent != base or not p.is_dir():
        return None
    return p


def list_projects(root: Path) -> list[dict]:
    base = root / "projects"
    out = []
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir() or d.name.startswith((".", "_")):
            continue
        files = []
        for f in sorted(d.iterdir(), key=lambda x: x.name.lower()):
            ext = f.suffix.lower()
            if f.is_file() and (ext in HTML_EXT or ext in VIDEO_EXT):
                if f.name.lower() in {"studio.html", "storyboard.html"}:
                    continue  # 편집실 · 스토리보드 자체는 영상이 아니다
                files.append({"name": f.name, "kind": "html" if ext in HTML_EXT else "video",
                              "mtime": f.stat().st_mtime})
        # 기본으로 열 파일: index.html → 가장 최근 html → 가장 최근 영상
        default = None
        names = [f["name"] for f in files]
        if "index.html" in names:
            default = "index.html"
        elif files:
            default = max(files, key=lambda f: (f["kind"] == "html", f["mtime"]))["name"]
        comments = read_comments(d)
        out.append({
            "name": d.name,
            "files": [{"name": f["name"], "kind": f["kind"]} for f in files],
            "default": default,
            "comments": len(comments),
            "open": sum(1 for c in comments if not c.get("done")),
        })
    return out


def read_comments(pdir: Path) -> list[dict]:
    f = pdir / "comments.json"
    if not f.is_file():
        return []
    try:
        data = json.loads(f.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    return data if isinstance(data, list) else []


def clean_comments(data) -> list[dict]:
    """받은 코멘트를 점검하고 시각 순으로 정렬한다. 형식이 틀리면 ValueError."""
    if not isinstance(data, list):
        raise ValueError("코멘트는 JSON 목록이어야 합니다")
    out = []
    for i, c in enumerate(data):
        if not isinstance(c, dict):
            raise ValueError(f"{i + 1}번째 코멘트가 객체가 아닙니다")
        try:
            t = round(float(c.get("t", 0)), 2)
        except (TypeError, ValueError):
            raise ValueError(f"{i + 1}번째 코멘트의 시각(t)이 숫자가 아닙니다")
        text = str(c.get("text", "")).strip()
        if not text:
            raise ValueError(f"{i + 1}번째 코멘트의 내용(text)이 비었습니다")
        item = dict(c)  # 덧붙인 칸(reply 등)은 그대로 둔다
        item.update({
            "t": max(0.0, t),
            "text": text,
            "done": bool(c.get("done", False)),
            "created": str(c.get("created") or datetime.now().isoformat(timespec="seconds")),
        })
        out.append(item)
    out.sort(key=lambda c: (c["t"], c["created"]))
    return out


def write_comments(pdir: Path, comments: list[dict]) -> None:
    f = pdir / "comments.json"
    tmp = f.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(comments, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, f)  # 저장 도중 끊겨도 파일이 반쯤 쓰이지 않게


class Handler(SimpleHTTPRequestHandler):
    root: Path = Path.cwd()

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(self.root), **kw)

    # 고친 파일이 새로고침하면 바로 보이도록 캐시를 끈다
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def log_message(self, fmt, *args):
        if "/api/" in (self.path or "") and self.command == "POST":
            sys.stderr.write(f"[편집실] {self.command} {unquote(self.path)}\n")

    def send_json(self, obj, status=HTTPStatus.OK):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def project_from_query(self):
        q = parse_qs(urlparse(self.path).query)
        name = (q.get("project") or [""])[0]
        pdir = project_dir(self.root, name)
        if pdir is None:
            self.send_json({"error": f"프로젝트를 찾을 수 없습니다: {name!r} (projects/ 아래 폴더 이름)"},
                           HTTPStatus.NOT_FOUND)
        return pdir

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/projects":
            return self.send_json({"root": self.root.name, "projects": list_projects(self.root)})
        if path == "/api/comments":
            pdir = self.project_from_query()
            if pdir is None:
                return
            with _lock:
                return self.send_json(clean_or_raw(read_comments(pdir)))
        # 첫 화면은 늘 이 스킬의 편집실. /studio.html 은 작업 폴더에 직접 만든 편집실이 있으면 그쪽을 연다.
        if path in ("/", "/studio") or (path == "/studio.html" and not (self.root / "studio.html").is_file()):
            return self.send_studio()
        if self.headers.get("Range"):
            return self.send_range()
        return super().do_GET()

    def send_range(self):
        """영상 재생바를 옮기려면 브라우저가 파일의 일부(Range)만 달라고 한다. 그 요청에 답한다."""
        fpath = Path(self.translate_path(self.path))
        if not fpath.is_file():
            return super().do_GET()
        size = fpath.stat().st_size
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if not m or (not m.group(1) and not m.group(2)):
            return super().do_GET()
        if m.group(1):
            start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else size - 1
        else:  # 끝에서부터 n 바이트
            start = max(0, size - int(m.group(2))); end = size - 1
        end = min(end, size - 1)
        if start > end:
            self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(HTTPStatus.PARTIAL_CONTENT)
        self.send_header("Content-Type", self.guess_type(str(fpath)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(fpath, "rb") as f:
            f.seek(start)
            left = end - start + 1
            try:
                while left > 0:
                    chunk = f.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass  # 브라우저가 중간에 끊는 것은 흔한 일

    def do_POST(self):
        path = urlparse(self.path).path
        if path != "/api/comments":
            return self.send_json({"error": "없는 주소입니다"}, HTTPStatus.NOT_FOUND)
        pdir = self.project_from_query()
        if pdir is None:
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self.send_json({"error": "너무 큽니다"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        try:
            data = json.loads(self.rfile.read(n).decode("utf-8") or "[]")
            comments = clean_comments(data)
        except (ValueError, UnicodeDecodeError) as e:
            return self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        with _lock:
            write_comments(pdir, comments)
        return self.send_json(comments)

    def send_studio(self):
        if not STUDIO_HTML.is_file():
            return self.send_json({"error": f"편집실 화면 파일이 없습니다: templates/studio.html"},
                                  HTTPStatus.INTERNAL_SERVER_ERROR)
        body = STUDIO_HTML.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def clean_or_raw(comments):
    try:
        return clean_comments(comments)
    except ValueError:
        return comments  # 사람이 손으로 고친 파일이 형식에 어긋나도 일단 보여 준다


def free_port(start: int) -> int:
    for port in list(range(start, start + 40)) + [0]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise SystemExit("빈 포트를 찾지 못했습니다")


def main():
    ap = argparse.ArgumentParser(description="편집실 서버(작업 폴더 서빙 + 코멘트 저장)")
    ap.add_argument("--root", default=".", help="작업 폴더(projects/ 가 들어 있는 폴더). 기본: 지금 폴더")
    ap.add_argument("--port", type=int, default=8765, help="쓸 포트(쓰고 있으면 다음 빈 포트). 기본 8765")
    ap.add_argument("--open", action="store_true", help="시작하면 기본 브라우저로 연다")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"작업 폴더가 없습니다: {root}")
    if not (root / "projects").is_dir():
        print(f"[알림] {root} 안에 projects 폴더가 없습니다. studio-setup 스킬로 작업 폴더를 먼저 만드세요.")

    Handler.root = root
    port = free_port(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    names = [p["name"] for p in list_projects(root)]
    print(f"편집실 주소: {url}")
    print(f"작업 폴더: {root}")
    print(f"프로젝트 {len(names)}개: {', '.join(names) if names else '(없음)'}")
    print("끝내려면 이 창에서 Ctrl+C", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n편집실 서버를 닫았습니다.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
