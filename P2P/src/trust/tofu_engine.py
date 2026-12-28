"""TOFU (Trust On First Use): nho fingerprint cua peer o lan gap dau tien.

Trang thai: NEW (chua quyet dinh), TRUSTED, BLOCKED, MISMATCH (khoa bi doi).
"""

import threading

from storage.storage_manager import StorageManager


class TOFUEngine:

    def __init__(self, profile="known_peers", data_dir="data/trust"):
        self.storage = StorageManager(data_dir)
        self.filename = profile + ".json"
        self.lock = threading.RLock()     # nhieu thread cung goi
        self.peers = self.storage.read_json(self.filename, {})

    def verify_peer(self, peer_id, fingerprint):
        with self.lock:
            record = self.peers.get(peer_id)
            if record is None:
                self.peers[peer_id] = {"fingerprint": fingerprint, "state": "NEW"}
                self.storage.write_json(self.filename, self.peers)
                return "NEW"
            if record["state"] == "BLOCKED":
                return "BLOCKED"
            if record["fingerprint"] != fingerprint:
                return "MISMATCH"
            return record["state"]

    def get_trust_state(self, peer_id):
        with self.lock:
            record = self.peers.get(peer_id)
            return record["state"] if record else "NEW"

    def _set_state(self, peer_id, state):
        with self.lock:
            if peer_id not in self.peers:
                return False
            self.peers[peer_id]["state"] = state
            self.storage.write_json(self.filename, self.peers)
            return True

    def trust_peer(self, peer_id):
        return self._set_state(peer_id, "TRUSTED")

    def block_peer(self, peer_id):
        return self._set_state(peer_id, "BLOCKED")

    def unblock_peer(self, peer_id):
        return self._set_state(peer_id, "TRUSTED")

    def is_blocked(self, peer_id):
        return self.get_trust_state(peer_id) == "BLOCKED"
