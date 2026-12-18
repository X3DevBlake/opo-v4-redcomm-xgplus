"""
OPO-QKD-12 Hybrid ML-KEM-1024 + QKD Session Security Library (v0.6.0)

Pure-Python stdlib-first implementation of the OPO v4.0 hybrid post-quantum +
quantum key distribution session layer:
- Dual-source key combiner: HKDF-SHA3-256(ikm = k_mlkem1024 || k_qkd, salt, info)
  preserving security if EITHER ML-KEM-1024 OR QKD remains unbroken (hybrid IND-CCA combiner).
- QBER (Quantum Bit Error Rate) operational envelope guard:
  * Operational threshold: QBER <= 0.08 (8.0% OPO-QKD-12 margin)
  * Hard theoretical BB84 abort: QBER >= 0.11 (11.0%) -> falls back to ML-KEM-only
    rekey alert or refuses QKD contribution cleanly.
- Automatic epoch & byte-budget key rotation with 1-epoch grace window for in-flight
  frames (zero-downtime rekeying).
- Authenticated session framing (XOR-CTR keystream derived from SHA3-256 + HMAC-SHA3-256
  tag, constant-time verify via `hmac.compare_digest`).
  NOTE: Uses pure-Python stdlib primitives for 4-platform Termux/Windows/Linux/macOS
  portability and deterministic verification; production deployments pair the same
  combiner interface with FIPS 203 (ML-KEM-1024) + AES-256-GCM hardware bindings.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple


QBER_OPERATIONAL_MAX = 0.08
QBER_BB84_HARD_ABORT = 0.11
MLKEM_1024_SHARED_SECRET_BYTES = 32
QKD_KEY_BYTES = 32


def hkdf_sha3_256(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    """RFC 5869 HKDF instantiated with HMAC-SHA3-256 (stdlib-only)."""
    if not salt:
        salt = b"\x00" * 32
    prk = hmac.new(salt, ikm, hashlib.sha3_256).digest()
    okm = bytearray()
    t = b""
    counter = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha3_256).digest()
        okm.extend(t)
        counter += 1
    return bytes(okm[:length])


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha3_256(key + nonce + counter.to_bytes(8, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


@dataclasses.dataclass
class KeyEpoch:
    epoch_id: int
    session_key: bytes
    qber: float
    qkd_active: bool
    created_at: float
    bytes_protected: int = 0
    max_bytes: int = 1_048_576  # 1 MiB default rotation budget
    max_age_s: float = 300.0

    def needs_rotation(self, now: Optional[float] = None) -> bool:
        t = time.monotonic() if now is None else now
        return (self.bytes_protected >= self.max_bytes) or ((t - self.created_at) >= self.max_age_s)


class HybridQkdSession:
    """OPO-QKD-12 Hybrid ML-KEM-1024 + QKD session key manager & authenticated framer."""

    def __init__(
        self,
        session_id: str = "opo-qkd-12-link0",
        max_bytes_per_epoch: int = 1_048_576,
        max_age_s: float = 300.0,
        deterministic_seed: Optional[bytes] = None,
    ):
        self.session_id = session_id
        self.max_bytes_per_epoch = max(64, int(max_bytes_per_epoch))
        self.max_age_s = max(1.0, float(max_age_s))
        self._seed = deterministic_seed
        self._epoch_counter = 0
        self.current: Optional[KeyEpoch] = None
        self.previous: Optional[KeyEpoch] = None
        self.rotation_history: List[Dict[str, Any]] = []

    def _derive_source_material(self, label: bytes, epoch_id: int) -> bytes:
        if self._seed is not None:
            return hashlib.sha3_256(self._seed + label + epoch_id.to_bytes(4, "big")).digest()
        return secrets.token_bytes(32)

    def establish_or_rotate(
        self,
        qber: float = 0.021,
        mlkem_secret: Optional[bytes] = None,
        qkd_secret: Optional[bytes] = None,
        require_qkd: bool = False,
    ) -> KeyEpoch:
        """
        Derive a new hybrid session epoch key via HKDF-SHA3-256.
        If QBER > QBER_OPERATIONAL_MAX, QKD material is rejected cleanly;
        when require_qkd=True, raises ValueError to enforce strict QKD-only links.
        """
        if qber < 0.0 or qber > 1.0:
            raise ValueError(f"Invalid QBER {qber}: must be in [0.0, 1.0]")

        next_id = self._epoch_counter + 1
        k_mlkem = mlkem_secret if mlkem_secret is not None else self._derive_source_material(b"mlkem1024", next_id)
        if len(k_mlkem) != MLKEM_1024_SHARED_SECRET_BYTES:
            raise ValueError(f"ML-KEM-1024 shared secret must be {MLKEM_1024_SHARED_SECRET_BYTES} bytes")

        qkd_usable = qber <= QBER_OPERATIONAL_MAX
        if not qkd_usable and require_qkd:
            raise ValueError(
                f"QBER {qber:.4f} exceeds operational threshold {QBER_OPERATIONAL_MAX:.2f} "
                f"(BB84 hard abort {QBER_BB84_HARD_ABORT:.2f})"
            )

        if qkd_usable:
            k_qkd = qkd_secret if qkd_secret is not None else self._derive_source_material(b"qkd-bb84", next_id)
            if len(k_qkd) != QKD_KEY_BYTES:
                raise ValueError(f"QKD secret must be {QKD_KEY_BYTES} bytes")
            ikm = k_mlkem + k_qkd
            mode = "hybrid_mlkem1024_qkd"
        else:
            ikm = k_mlkem
            mode = "mlkem1024_fallback_qber_high"

        info = f"OPO-QKD-12|{self.session_id}|epoch={next_id}|{mode}".encode("utf-8")
        salt = hashlib.sha3_256(f"{self.session_id}:{next_id}".encode("utf-8")).digest()
        session_key = hkdf_sha3_256(ikm=ikm, salt=salt, info=info, length=32)

        self.previous = self.current
        self._epoch_counter = next_id
        self.current = KeyEpoch(
            epoch_id=next_id,
            session_key=session_key,
            qber=qber,
            qkd_active=qkd_usable,
            created_at=time.monotonic(),
            max_bytes=self.max_bytes_per_epoch,
            max_age_s=self.max_age_s,
        )
        self.rotation_history.append(
            {
                "epoch_id": next_id,
                "mode": mode,
                "qber": round(qber, 5),
                "qkd_active": qkd_usable,
                "key_fingerprint": hashlib.sha3_256(session_key).hexdigest()[:16],
            }
        )
        return self.current

    def _get_epoch(self, epoch_id: int) -> Optional[KeyEpoch]:
        if self.current and self.current.epoch_id == epoch_id:
            return self.current
        if self.previous and self.previous.epoch_id == epoch_id:
            return self.previous
        return None

    def seal_frame(self, plaintext: bytes, aad: bytes = b"") -> Dict[str, Any]:
        """Encrypt and authenticate a session frame, auto-rotating if budget reached."""
        if self.current is None:
            self.establish_or_rotate()
        assert self.current is not None
        if self.current.needs_rotation():
            self.establish_or_rotate(qber=self.current.qber)

        ep = self.current
        nonce = (
            hashlib.sha3_256(self._seed + ep.epoch_id.to_bytes(4, "big") + ep.bytes_protected.to_bytes(8, "big")).digest()[:16]
            if self._seed is not None
            else secrets.token_bytes(16)
        )
        enc_key = hkdf_sha3_256(ep.session_key, nonce, b"enc", 32)
        mac_key = hkdf_sha3_256(ep.session_key, nonce, b"mac", 32)
        ks = _keystream(enc_key, nonce, len(plaintext))
        ciphertext = bytes(a ^ b for a, b in zip(plaintext, ks))
        tag = hmac.new(mac_key, aad + nonce + ep.epoch_id.to_bytes(4, "big") + ciphertext, hashlib.sha3_256).digest()
        ep.bytes_protected += len(plaintext)
        return {
            "epoch_id": ep.epoch_id,
            "nonce_hex": nonce.hex(),
            "ciphertext_hex": ciphertext.hex(),
            "tag_hex": tag.hex(),
        }

    def open_frame(self, frame: Dict[str, Any], aad: bytes = b"") -> Tuple[bool, bytes]:
        """Verify MAC tag (supporting current + 1-epoch grace window) and decrypt."""
        epoch_id = int(frame.get("epoch_id", -1))
        ep = self._get_epoch(epoch_id)
        if ep is None:
            return False, b""
        try:
            nonce = bytes.fromhex(frame["nonce_hex"])
            ciphertext = bytes.fromhex(frame["ciphertext_hex"])
            tag = bytes.fromhex(frame["tag_hex"])
        except (KeyError, ValueError):
            return False, b""

        enc_key = hkdf_sha3_256(ep.session_key, nonce, b"enc", 32)
        mac_key = hkdf_sha3_256(ep.session_key, nonce, b"mac", 32)
        expected = hmac.new(mac_key, aad + nonce + epoch_id.to_bytes(4, "big") + ciphertext, hashlib.sha3_256).digest()
        if not hmac.compare_digest(tag, expected):
            return False, b""
        ks = _keystream(enc_key, nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, ks))
        return True, plaintext

    def summary(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "current_epoch": self.current.epoch_id if self.current else 0,
            "qkd_active": self.current.qkd_active if self.current else False,
            "qber": self.current.qber if self.current else None,
            "qber_operational_max": QBER_OPERATIONAL_MAX,
            "qber_bb84_hard_abort": QBER_BB84_HARD_ABORT,
            "rotations": len(self.rotation_history),
            "grace_epoch": self.previous.epoch_id if self.previous else None,
        }


def run_qkd_benchmark(frames: int = 250, payload_bytes: int = 256) -> Dict[str, Any]:
    """Deterministic offline benchmark verifying hybrid derivation, rotation, and AEAD-MAC framing."""
    sess = HybridQkdSession(
        session_id="opo-qkd-12-bench",
        max_bytes_per_epoch=payload_bytes * 50,
        deterministic_seed=b"opo-v4-qkd-deterministic-seed-01",
    )
    sess.establish_or_rotate(qber=0.018)
    payload = b"OPO-QKD-12-FRAME-" + (b"X" * max(0, payload_bytes - 17))
    aad = b"redcomm-xgplus-scion-hdr"

    t0 = time.perf_counter()
    verified = 0
    for _ in range(frames):
        fr = sess.seal_frame(payload, aad=aad)
        ok, pt = sess.open_frame(fr, aad=aad)
        if ok and pt == payload:
            verified += 1
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "ok": verified == frames,
        "frames_sent": frames,
        "frames_verified": verified,
        "rotations": len(sess.rotation_history),
        "elapsed_ms": elapsed_ms,
        "throughput_frames_per_sec": round((frames / (elapsed_ms / 1000.0)), 1) if elapsed_ms > 0 else 0.0,
        "qber_operational_max": QBER_OPERATIONAL_MAX,
    }
