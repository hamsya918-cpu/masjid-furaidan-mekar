#!/usr/bin/env python3
"""Server lokal & sinkronisasi pengaturan LAN (Wi-Fi / Hotspot / Tethering)
untuk Layar Jadwal Sholat Masjid. Hanya memakai Python standard library.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import posixpath
import secrets
import socket
import sys
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(APP_DIR, "dam_lan_state.json")
ADMIN_FILE = os.path.join(APP_DIR, "dam_lan_admin.json")
MAX_BODY_BYTES = 25 * 1024 * 1024  # 25 MB (mendukung logo/QRIS/foto base64)
BLOCKED_EXTS = {".py", ".bat", ".cmd", ".ps1", ".gs", ".txt"}
BLOCKED_NAMES = {"dam_lan_state.json", "dam_lan_admin.json"}

_lock = threading.Lock()
_sessions: set[str] = set()
_remote_event: dict = {"ts": 0, "type": "", "clientId": ""}


def _record_remote_event(ev_type: str, client_id: str) -> dict:
    now_ms = int(time.time() * 1000)
    cid = str(client_id or "").strip()[:80]
    with _lock:
        prev_ts = int(_remote_event.get("ts") or 0)
        ts = max(now_ms, prev_ts + 1)
        _remote_event["ts"] = ts
        _remote_event["type"] = ev_type
        _remote_event["clientId"] = cid
        return dict(_remote_event)


def _record_scan_event(client_id: str, remote_ip: str) -> dict:
    now_ms = int(time.time() * 1000)
    cid = str(client_id or "").strip()[:80]
    ip = str(remote_ip or "").strip()
    with _lock:
        prev_ts = int(_remote_event.get("ts") or 0)
        # Hindari notifikasi ganda bila GET ?admin=1 dan POST /api/remote/ping datang berurutan dari HP yang sama
        if _remote_event.get("type") == "scan" and _remote_event.get("clientId") == f"ip:{ip}" and (now_ms - prev_ts) < 5000:
            _remote_event["clientId"] = cid
            return dict(_remote_event)
        ts = max(now_ms, prev_ts + 1)
        _remote_event["ts"] = ts
        _remote_event["type"] = "scan"
        _remote_event["clientId"] = cid
        return dict(_remote_event)


def _get_remote_event() -> dict:
    with _lock:
        return dict(_remote_event)


def _atomic_write_json(path: str, payload: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)


def _read_json(path: str):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _hash_password(salt: str, password: str) -> str:
    return hashlib.sha256((salt + ":" + password).encode("utf-8")).hexdigest()


def _ip_rank(ip_str: str, primary: str | None) -> tuple:
    if ip_str == primary:
        return (0, ip_str)
    try:
        addr = ipaddress.IPv4Address(ip_str)
    except ValueError:
        return (9, ip_str)
    # Prioritaskan subnet Wi-Fi rumah, Hotspot Android/Windows/iPhone, & Tethering USB
    if ip_str.startswith(("192.168.", "172.20.10.")):
        return (1, ip_str)
    if addr.is_private:
        return (2, ip_str)
    return (3, ip_str)


def get_lan_ips() -> list[str]:
    primary = None
    for target in (("8.8.8.8", 80), ("1.1.1.1", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.2)
                s.connect(target)
                cand = s.getsockname()[0]
                if cand and not cand.startswith(("127.", "169.254.", "0.")):
                    primary = cand
                    break
        except OSError:
            pass

    found: set[str] = set()
    if primary:
        found.add(primary)
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            cand = info[4][0]
            if cand and not cand.startswith(("127.", "169.254.", "0.")):
                found.add(cand)
    except OSError:
        pass

    return sorted(found, key=lambda x: _ip_rank(x, primary))


def _load_state_meta():
    obj = _read_json(STATE_FILE)
    if not isinstance(obj, dict) or not isinstance(obj.get("data"), dict):
        return None, 0
    try:
        ts = int(obj.get("updatedAt") or 0)
    except (TypeError, ValueError):
        ts = 0
    return obj["data"], ts


def _has_admin() -> bool:
    adm = _read_json(ADMIN_FILE)
    return isinstance(adm, dict) and bool(adm.get("user")) and bool(adm.get("salt")) and bool(adm.get("hash"))


class DamHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".html": "text/html; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
        ".woff2": "font/woff2",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=APP_DIR, **kwargs)

    def log_message(self, fmt: str, *args) -> None:
        # Senyapkan log polling rutin agar jendela console tetap rapi
        try:
            msg = fmt % args
        except Exception:
            msg = fmt
        if "/api/state" in msg and "200" in msg:
            return
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), msg))

    def _send_json(self, code: int, data: dict) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _read_body_json(self):
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            return None, (HTTPStatus.LENGTH_REQUIRED, {"ok": False, "error": "Content-Length wajib ada"})
        try:
            length = int(raw_len)
        except ValueError:
            return None, (HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Content-Length tidak valid"})
        if length < 0 or length > MAX_BODY_BYTES:
            return None, (HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": "Ukuran data melebihi batas 25 MB"})
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            obj = json.loads(body.decode("utf-8"))
        except Exception:
            return None, (HTTPStatus.BAD_REQUEST, {"ok": False, "error": "JSON tidak valid"})
        if not isinstance(obj, dict):
            return None, (HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Format JSON harus berupa objek"})
        return obj, None

    def _get_token(self) -> str:
        auth = self.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return (self.headers.get("X-Dam-Token") or "").strip()

    def _is_authed(self) -> bool:
        tok = self._get_token()
        if not tok:
            return False
        with _lock:
            return tok in _sessions

    def _is_blocked_static(self, path_only: str) -> bool:
        norm = posixpath.normpath(unquote(path_only)).lstrip("/")
        if not norm or norm == ".":
            return False
        parts = [p for p in norm.split("/") if p]
        if any(p.startswith(".") or p == ".." for p in parts):
            return True
        name = parts[-1].lower()
        if name in BLOCKED_NAMES or name.endswith(".tmp"):
            return True
        _, ext = os.path.splitext(name)
        if ext in BLOCKED_EXTS:
            return True
        return False

    def end_headers(self) -> None:
        if getattr(self, "_revalidate_static", False):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        self._revalidate_static = False
        if parsed.path == "/api/info":
            port = self.server.server_address[1]
            ips = get_lan_ips()
            with _lock:
                _, updated_at = _load_state_meta()
                has_adm = _has_admin()
                rev = dict(_remote_event)
            self._send_json(HTTPStatus.OK, {
                "ok": True,
                "lanSync": True,
                "port": port,
                "ips": ips,
                "urls": [f"http://{ip}:{port}/index.html?admin=1" for ip in ips],
                "displayUrls": [f"http://{ip}:{port}/index.html" for ip in ips],
                "updatedAt": updated_at,
                "hasAdmin": has_adm,
                "remoteEvent": rev,
            })
            return

        if parsed.path == "/api/state":
            qs = parse_qs(parsed.query)
            since_raw = (qs.get("since") or ["0"])[0]
            try:
                since = int(since_raw)
            except ValueError:
                since = 0
            with _lock:
                data, updated_at = _load_state_meta()
                rev = dict(_remote_event)
            if data is None:
                self._send_json(HTTPStatus.OK, {
                    "ok": True, "hasData": False, "changed": False, "updatedAt": 0, "remoteEvent": rev
                })
                return
            if since >= updated_at:
                self._send_json(HTTPStatus.OK, {
                    "ok": True, "hasData": True, "changed": False, "updatedAt": updated_at, "remoteEvent": rev
                })
                return
            self._send_json(HTTPStatus.OK, {
                "ok": True, "hasData": True, "changed": True, "updatedAt": updated_at, "data": data, "remoteEvent": rev
            })
            return

        if parsed.path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return

        if self._is_blocked_static(parsed.path):
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Tidak ditemukan"})
            return

        lower_path = parsed.path.lower()
        if lower_path in ("/", "/index.html", "/sw.js", "/manifest.json"):
            self._revalidate_static = True
        if lower_path in ("/", "/index.html"):
            qs = parse_qs(parsed.query)
            if (qs.get("admin") or [""])[0] == "1":
                remote_ip = self.client_address[0]
                local_ips = {"127.0.0.1", "::1", *get_lan_ips()}
                if remote_ip not in local_ips:
                    _record_scan_event(f"ip:{remote_ip}", remote_ip)

        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/") or self._is_blocked_static(parsed.path):
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return
        try:
            super().do_HEAD()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        body, err = self._read_body_json()
        if err:
            self._send_json(err[0], err[1])
            return

        if parsed.path == "/api/remote/ping":
            ev = str(body.get("event") or "").strip().lower()
            if ev != "scan":
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Event tidak valid"})
                return
            remote_ip = self.client_address[0]
            cid = str(body.get("clientId") or self.headers.get("X-Dam-Client") or remote_ip).strip()[:80]
            rev = _record_scan_event(cid, remote_ip)
            self._send_json(HTTPStatus.OK, {"ok": True, "remoteEvent": rev})
            return

        if parsed.path == "/api/auth/setup":
            user = str(body.get("user") or "").strip()
            password = str(body.get("pass") or "")
            if not user or len(password) < 6:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Username wajib diisi dan password minimal 6 karakter"})
                return
            with _lock:
                if _has_admin():
                    self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": "Akun admin sudah ada — silakan login"})
                    return
                salt = secrets.token_hex(12)
                digest = _hash_password(salt, password)
                _atomic_write_json(ADMIN_FILE, {"user": user, "salt": salt, "hash": digest})
                tok = secrets.token_hex(24)
                _sessions.add(tok)
            cid = str(body.get("clientId") or self.headers.get("X-Dam-Client") or self.client_address[0]).strip()[:80]
            _record_remote_event("setup", cid)
            self._send_json(HTTPStatus.OK, {"ok": True, "user": user, "token": tok})
            return

        if parsed.path == "/api/auth/login":
            user = str(body.get("user") or "").strip()
            password = str(body.get("pass") or "")
            with _lock:
                adm = _read_json(ADMIN_FILE)
                if not isinstance(adm, dict) or not adm.get("user"):
                    self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": "Akun admin belum dibuat"})
                    return
                expected = str(adm.get("hash") or "")
                calc = _hash_password(str(adm.get("salt") or ""), password)
                if user == str(adm.get("user")) and hmac.compare_digest(calc, expected):
                    tok = secrets.token_hex(24)
                    _sessions.add(tok)
                    cid = str(body.get("clientId") or self.headers.get("X-Dam-Client") or self.client_address[0]).strip()[:80]
                    now_ms = int(time.time() * 1000)
                    _remote_event["ts"] = max(now_ms, int(_remote_event.get("ts") or 0) + 1)
                    _remote_event["type"] = "login"
                    _remote_event["clientId"] = cid
                    self._send_json(HTTPStatus.OK, {"ok": True, "user": user, "token": tok})
                    return
            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Username atau password salah"})
            return

        if parsed.path == "/api/auth/logout":
            tok = self._get_token()
            if tok:
                with _lock:
                    _sessions.discard(tok)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if parsed.path == "/api/auth/change":
            cur_pass = str(body.get("curPass") or "")
            new_user = str(body.get("newUser") or "").strip()
            new_pass = str(body.get("newPass") or "")
            if new_pass and len(new_pass) < 6:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Password baru minimal 6 karakter"})
                return
            with _lock:
                adm = _read_json(ADMIN_FILE)
                if not isinstance(adm, dict) or not adm.get("user"):
                    self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": "Belum ada akun admin"})
                    return
                calc = _hash_password(str(adm.get("salt") or ""), cur_pass)
                if not hmac.compare_digest(calc, str(adm.get("hash") or "")):
                    self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Password saat ini salah"})
                    return
                final_user = new_user or str(adm["user"])
                salt = str(adm["salt"])
                digest = str(adm["hash"])
                if new_pass:
                    salt = secrets.token_hex(12)
                    digest = _hash_password(salt, new_pass)
                _atomic_write_json(ADMIN_FILE, {"user": final_user, "salt": salt, "hash": digest})
                tok = secrets.token_hex(24)
                _sessions.add(tok)
            self._send_json(HTTPStatus.OK, {"ok": True, "user": final_user, "token": tok})
            return

        if parsed.path == "/api/state":
            if not self._is_authed():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sesi admin tidak valid — silakan login ulang"})
                return
            data = body.get("data")
            if not isinstance(data, dict) or not isinstance(data.get("mosque"), dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Data pengaturan tidak valid"})
                return
            now_ms = int(time.time() * 1000)
            with _lock:
                _, prev_ts = _load_state_meta()
                try:
                    req_ts = int(body.get("updatedAt") or 0)
                except (TypeError, ValueError):
                    req_ts = 0
                new_ts = max(now_ms, req_ts, prev_ts + 1)
                data["updatedAt"] = new_ts
                _atomic_write_json(STATE_FILE, {"updatedAt": new_ts, "data": data})
                cid = str(body.get("clientId") or self.headers.get("X-Dam-Client") or self.client_address[0]).strip()[:80]
                _remote_event["ts"] = max(now_ms, int(_remote_event.get("ts") or 0) + 1)
                _remote_event["type"] = "save"
                _remote_event["clientId"] = cid
            self._send_json(HTTPStatus.OK, {"ok": True, "updatedAt": new_ts})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Endpoint tidak ditemukan"})


def main() -> None:
    port = 8080
    if len(sys.argv) >= 2:
        for i, arg in enumerate(sys.argv[1:]):
            if arg == "--port" and i + 2 <= len(sys.argv) - 1:
                port = int(sys.argv[i + 2])
            elif arg.isdigit():
                port = int(arg)
    port = int(os.environ.get("PORT", port))

    class ReusableThreadingServer(ThreadingHTTPServer):
        allow_reuse_address = True
        daemon_threads = True

    server = ReusableThreadingServer(("0.0.0.0", port), DamHandler)
    ips = get_lan_ips()
    print("================================================================")
    print("  DAM Masjid - Server Lokal & Pengaturan Wi-Fi / Hotspot")
    print(f"  Layar TV / PC      : http://localhost:{port}/index.html")
    if ips:
        print("  Pengaturan dari HP (Wi-Fi / Hotspot / Tethering yang sama):")
        for ip in ips:
            print(f"    -> http://{ip}:{port}/index.html?admin=1")
    else:
        print("  [INFO] Belum ada IP Wi-Fi/Hotspot terdeteksi (coba cek koneksi).")
    print("  Jika HP gagal membuka alamat di atas, klik 'Izinkan akses'")
    print("  pada jendela Windows Defender Firewall (jaringan Private/Public).")
    print("================================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
