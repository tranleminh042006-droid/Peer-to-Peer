"""Web Server cho P2PChat (khong can cai them Flask/FastAPI).

Dat file nay tai: P2PChat/web_server.py (cung cap voi main.py)
Dat giao dien tai: P2PChat/web/index.html

Cach chay:
    python web_server.py                                          # P2P: 5000, Web: 8000
    python web_server.py --port 5001 --web-port 8001 --name Alice
    python web_server.py --port 5002 --web-port 8002 --name Bob
"""

import argparse
import json
import logging
import mimetypes
import os
import queue
import re
import sys
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config import DEFAULT_LISTEN_PORT
from network.node import P2PNode
from storage.contact_book import ContactBook

logger = logging.getLogger("p2pchat.web")


def _safe_name(filename: str) -> str:
    name = os.path.basename(filename or "file.bin").strip()
    name = re.sub(r"[^\w.\-() ]+", "_", name)
    return name[:120] or "file.bin"


class P2PWebBridge:
    """Cau noi giua P2PNode / ContactBook va giao dien Web (REST + SSE)."""

    def __init__(self, host: str, port: int, username: str):
        self.host = host
        self.port = port
        self.username = username

        suffix = "" if port == DEFAULT_LISTEN_PORT else f"_{port}"
        self.contacts = ContactBook(data_dir="data", filename=f"contacts{suffix}.json")
        self.upload_dir = BASE_DIR / f"web_uploads{suffix}"
        self.upload_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._sse_clients: list[queue.Queue] = []
        self.pending_trust: dict[str, dict] = {}
        self.active_transfers: dict[str, dict] = {}
        self._temp_uploads: dict[str, Path] = {}

        self.node = P2PNode(
            host=host,
            port=port,
            username=username,
            ui_root=None,
            on_peer_discovered=self._on_peer_discovered,
            on_message_received=self._on_message_received,
            on_transfer_progress=self._on_transfer_progress,
            on_transfer_complete=self._on_transfer_complete,
            on_trust_required=self._on_trust_required,
            on_error=self._on_error,
        )
        self.node.on_transfer_started = self._on_transfer_started
        self.node.on_typing = self._on_typing
        self.node.on_message_status = self._on_message_status
        self.node.on_group_message = self._on_group_message
        self.node.on_group_update = self._on_group_update
        self.node.on_suggested_peers = self._on_suggested_peers

    def start(self) -> bool:
        return self.node.start()

    def stop(self) -> None:
        with self._lock:
            for q in list(self._sse_clients):
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
            self._sse_clients.clear()
        self.node.stop()

    # ------------------------------------------------------------------
    # SSE Pub/Sub
    # ------------------------------------------------------------------

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=250)
        with self._lock:
            self._sse_clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._sse_clients:
                self._sse_clients.remove(q)

    def broadcast(self, event_type: str, data: dict) -> None:
        payload = {"type": event_type, "data": data, "ts": time.time()}
        with self._lock:
            clients = list(self._sse_clients)
        for q in clients:
            try:
                q.put_nowait(payload)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except queue.Empty:
                    pass

    # ------------------------------------------------------------------
    # Callbacks tu P2PNode
    # ------------------------------------------------------------------

    def _enrich_peer(self, info: dict) -> dict:
        out = dict(info)
        pid = out.get("peer_id", "")
        if pid:
            out["latency_ms"] = self.node.get_latency(pid)
            out["trust_state"] = self.node.get_trust_state(pid) or out.get("trust_state", "NEW")
            contact = self.contacts.get(pid)
            if contact:
                out["contact"] = contact
                if contact.get("alias"):
                    out["alias"] = contact["alias"]
        return out

    def _on_peer_discovered(self, peer_info: dict) -> None:
        pid = peer_info.get("peer_id")
        if not pid or pid == self.node.get_local_peer_id():
            return
        self.broadcast("peer", self._enrich_peer(peer_info))

    def _on_message_received(self, peer_id: str, text: str, timestamp: float) -> None:
        self.broadcast("message", {
            "peer_id": peer_id,
            "direction": "in",
            "content": text,
            "ts": timestamp or time.time(),
        })

    def _on_typing(self, peer_id: str) -> None:
        self.broadcast("typing", {"peer_id": peer_id})

    def _on_message_status(self, peer_id: str, message_id: str, status: str) -> None:
        self.broadcast("message_status", {
            "peer_id": peer_id,
            "message_id": message_id,
            "status": status,
        })

    def _on_transfer_started(self, transfer_id, peer_id, name, size, direction) -> None:
        item = {
            "id": transfer_id,
            "peer_id": peer_id,
            "name": name,
            "size": size,
            "direction": direction,
            "percent": 0,
        }
        with self._lock:
            self.active_transfers[transfer_id] = item
        self.broadcast("transfer_started", item)

    def _on_transfer_progress(self, transfer_id: str, percent: int) -> None:
        with self._lock:
            if transfer_id in self.active_transfers:
                self.active_transfers[transfer_id]["percent"] = percent
                peer_id = self.active_transfers[transfer_id]["peer_id"]
            else:
                peer_id = None
        self.broadcast("transfer_progress", {
            "id": transfer_id,
            "peer_id": peer_id,
            "percent": percent,
        })

    def _on_transfer_complete(self, transfer_id: str, filepath: str, success: bool) -> None:
        with self._lock:
            info = self.active_transfers.pop(transfer_id, {})
            temp_path = self._temp_uploads.pop(transfer_id, None)

        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass

        filename = os.path.basename(filepath) if filepath else info.get("name", "")
        download_url = ""
        if success and info.get("direction") == "in" and filename:
            download_url = f"/api/downloads/{urllib.parse.quote(filename)}"

        self.broadcast("transfer_complete", {
            "id": transfer_id,
            "peer_id": info.get("peer_id"),
            "direction": info.get("direction", ""),
            "filename": filename,
            "success": bool(success),
            "download_url": download_url,
        })

    def _on_trust_required(self, peer_id: str, fingerprint: str, state: str) -> None:
        req = {
            "peer_id": peer_id,
            "fingerprint": fingerprint,
            "state": str(state),
        }
        with self._lock:
            self.pending_trust[peer_id] = req
        self.broadcast("trust_required", req)

    def _on_group_message(self, group_id: str, peer_id: str, sender_name: str, text: str) -> None:
        self.broadcast("group_message", {
            "group_id": group_id,
            "peer_id": peer_id,
            "sender": sender_name,
            "content": text,
            "ts": time.time(),
        })

    def _on_group_update(self, group_id: str) -> None:
        self.broadcast("group_update", {
            "group_id": group_id,
            "groups": self.node.get_groups(),
        })

    def _on_suggested_peers(self, suggested_list: list) -> None:
        self.broadcast("suggested_peers", {"peers": suggested_list})

    def _on_error(self, message: str) -> None:
        self.broadcast("error", {"message": str(message)})

    # ------------------------------------------------------------------
    # State snapshot & Actions
    # ------------------------------------------------------------------

    def get_state(self) -> dict:
        my_id = self.node.get_local_peer_id()
        peers = [
            self._enrich_peer(p)
            for p in self.node.get_peers()
            if p.get("peer_id") != my_id
        ]
        with self._lock:
            pending_trust = list(self.pending_trust.values())
            transfers = list(self.active_transfers.values())

        return {
            "me": {
                "peer_id": my_id,
                "fingerprint": self.node.get_local_fingerprint(),
                "username": self.username,
                "host": self.host,
                "port": self.port,
            },
            "peers": peers,
            "groups": self.node.get_groups(),
            "contacts": self.contacts.all(),
            "suggested_peers": self.node.get_suggested_peers(),
            "pending_trust": pending_trust,
            "transfers": transfers,
        }

    def register_temp_upload(self, transfer_id: str, path: Path) -> None:
        with self._lock:
            self._temp_uploads[transfer_id] = path


def make_handler(bridge: P2PWebBridge, html_path: Path):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            logger.debug("%s - %s", self.address_string(), fmt % args)

        def _send_json(self, payload: dict, status: int = 200):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        # ----------------------------- GET -----------------------------

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                if not html_path.is_file():
                    self._send_json({"error": f"Khong tim thay {html_path}"}, 404)
                    return
                body = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/state":
                self._send_json(bridge.get_state())
                return

            if path == "/api/history":
                peer_id = (query.get("peer_id") or [None])[0]
                group_id = (query.get("group_id") or [None])[0]
                rows = bridge.node.get_history(peer_id=peer_id, group_id=group_id)
                self._send_json({"messages": rows})
                return

            if path == "/api/events":
                self._handle_sse()
                return

            if path.startswith("/api/downloads/"):
                raw_name = urllib.parse.unquote(path[len("/api/downloads/"):])
                self._handle_download(raw_name)
                return

            self._send_json({"error": "Not found"}, 404)

        def _handle_sse(self):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()

            q = bridge.subscribe()
            try:
                init_msg = f"data: {json.dumps({'type': 'connected', 'data': {}}, ensure_ascii=False)}\n\n"
                self.wfile.write(init_msg.encode("utf-8"))
                self.wfile.flush()

                while True:
                    try:
                        event = q.get(timeout=15.0)
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        continue

                    if event is None:
                        break
                    chunk = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                bridge.unsubscribe(q)

        def _handle_download(self, filename: str):
            safe = Path(filename).name
            if not safe or safe != filename or safe in (".", ".."):
                self._send_json({"error": "Ten file khong hop le"}, 400)
                return
            dl_dir = Path(bridge.node.download_dir).resolve()
            target = (dl_dir / safe).resolve()
            if dl_dir not in target.parents or not target.is_file():
                self._send_json({"error": "Khong tim thay file"}, 404)
                return

            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{safe}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        # ----------------------------- POST ----------------------------

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)

            if path == "/api/upload":
                self._handle_upload(query)
                return

            try:
                body = self._read_json()
            except Exception:
                self._send_json({"error": "JSON khong hop le"}, 400)
                return

            if path == "/api/discover":
                bridge.node.discover_peers()
                self._send_json({"ok": True})
                return

            if path == "/api/connect":
                ip = str(body.get("ip", "")).strip()
                port = body.get("port")
                ok = bridge.node.connect(ip, port)
                self._send_json({"ok": bool(ok)})
                return

            if path == "/api/disconnect":
                peer_id = str(body.get("peer_id", ""))
                ok = bridge.node.disconnect(peer_id)
                self._send_json({"ok": bool(ok)})
                return

            if path == "/api/send":
                peer_id = str(body.get("peer_id", ""))
                text = str(body.get("text", "")).strip()
                if not peer_id or not text:
                    self._send_json({"ok": False, "error": "Thieu peer_id hoac noi dung"}, 400)
                    return
                ok = bridge.node.send_message(peer_id, text)
                self._send_json({"ok": bool(ok), "ts": time.time()})
                return

            if path == "/api/typing":
                peer_id = str(body.get("peer_id", ""))
                if peer_id:
                    bridge.node.send_typing(peer_id)
                self._send_json({"ok": True})
                return

            if path == "/api/trust":
                peer_id = str(body.get("peer_id", ""))
                action = str(body.get("action", "")).lower()
                ok = False
                if action == "trust":
                    ok = bridge.node.trust_peer(peer_id)
                elif action == "block":
                    ok = bridge.node.block_peer(peer_id)
                elif action == "unblock":
                    ok = bridge.node.unblock_peer(peer_id)
                with bridge._lock:
                    bridge.pending_trust.pop(peer_id, None)
                self._send_json({"ok": bool(ok), "trust_state": bridge.node.get_trust_state(peer_id)})
                return

            if path == "/api/cancel-transfer":
                tid = str(body.get("transfer_id", ""))
                ok = bridge.node.cancel_transfer(tid)
                self._send_json({"ok": bool(ok)})
                return

            if path == "/api/contacts":
                peer_id = str(body.get("peer_id", "")).strip()
                if not peer_id:
                    self._send_json({"ok": False, "error": "Thieu peer_id"}, 400)
                    return
                record = bridge.contacts.upsert(
                    peer_id,
                    username=body.get("username"),
                    address=body.get("address"),
                    alias=str(body.get("alias", "")).strip(),
                    fingerprint=body.get("fingerprint", ""),
                )
                self._send_json({"ok": True, "contact": record, "contacts": bridge.contacts.all()})
                return

            if path == "/api/contacts/delete":
                peer_id = str(body.get("peer_id", "")).strip()
                ok = bridge.contacts.remove(peer_id)
                self._send_json({"ok": bool(ok), "contacts": bridge.contacts.all()})
                return

            if path == "/api/groups":
                name = str(body.get("name", "")).strip()
                members = body.get("member_ids") or []
                gid = bridge.node.create_group(name, list(members))
                if not gid:
                    self._send_json({"ok": False, "error": "Khong tao duoc nhom"}, 400)
                    return
                self._send_json({"ok": True, "group_id": gid, "groups": bridge.node.get_groups()})
                return

            if path == "/api/groups/send":
                gid = str(body.get("group_id", ""))
                text = str(body.get("text", "")).strip()
                if not gid or not text:
                    self._send_json({"ok": False, "error": "Thieu group_id hoac noi dung"}, 400)
                    return
                sent, queued = bridge.node.send_group_message(gid, text)
                self._send_json({"ok": True, "sent": sent, "queued": queued, "ts": time.time()})
                return

            if path == "/api/pex":
                peer_id = str(body.get("peer_id", ""))
                ok = bridge.node.request_peers(peer_id)
                self._send_json({"ok": bool(ok)})
                return

            self._send_json({"error": "Not found"}, 404)

        def _handle_upload(self, query: dict):
            peer_id = (query.get("peer_id") or [""])[0]
            raw_name = (query.get("filename") or ["file.bin"])[0]
            length = int(self.headers.get("Content-Length", "0") or 0)
            if not peer_id or length <= 0:
                self._send_json({"ok": False, "error": "Thieu peer_id hoac file rong"}, 400)
                return

            safe = _safe_name(raw_name)
            dest = bridge.upload_dir / f"{int(time.time() * 1000)}_{safe}"
            remaining = length
            try:
                with dest.open("wb") as f:
                    while remaining > 0:
                        chunk = self.rfile.read(min(65536, remaining))
                        if not chunk:
                            break
                        f.write(chunk)
                        remaining -= len(chunk)
            except OSError as exc:
                dest.unlink(missing_ok=True)
                self._send_json({"ok": False, "error": f"Loi luu file tam: {exc}"}, 500)
                return

            tid = bridge.node.send_file(peer_id, str(dest))
            if not tid:
                dest.unlink(missing_ok=True)
                self._send_json({"ok": False, "error": "Khong the gui file (kiem tra ket noi/trang thai peer)"}, 400)
                return

            bridge.register_temp_upload(tid, dest)
            self._send_json({"ok": True, "transfer_id": tid, "filename": safe})

    return Handler


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def parse_args():
    parser = argparse.ArgumentParser(description="P2PChat Web App Server")
    parser.add_argument("-p", "--port", type=int, default=DEFAULT_LISTEN_PORT, help="Cong TCP cua P2PNode (mac dinh 5000)")
    parser.add_argument("-w", "--web-port", type=int, default=8000, help="Cong giao dien Web (mac dinh 8000)")
    parser.add_argument("-u", "--name", type=str, default=None, help="Ten hien thi")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Dia chi bind P2PNode")
    parser.add_argument("--no-browser", action="store_true", help="Khong tu dong mo trinh duyet")
    args = parser.parse_args()
    name = (args.name or f"User-{args.port}").strip()
    return args.host, args.port, args.web_port, name, args.no_browser


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] (%(threadName)s) %(message)s",
        datefmt="%H:%M:%S",
    )
    host, p2p_port, web_port, username, no_browser = parse_args()

    html_path = BASE_DIR / "web" / "index.html"
    if not html_path.is_file():
        html_path = BASE_DIR / "index.html"

    bridge = P2PWebBridge(host=host, port=p2p_port, username=username)
    if not bridge.start():
        logger.error("Khong the khoi dong P2PNode tren cong %s", p2p_port)
        sys.exit(1)

    server = ReusableThreadingHTTPServer(("127.0.0.1", web_port), make_handler(bridge, html_path))
    url = f"http://127.0.0.1:{web_port}"
    logger.info("P2PChat Web App dang chay tai %s (P2P port %s, user %s)", url, p2p_port, username)

    if not no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Dang dung P2PChat Web App...")
    finally:
        server.shutdown()
        server.server_close()
        bridge.stop()


if __name__ == "__main__":
    main()