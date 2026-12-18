# -*- coding: utf-8 -*-
"""Rebuild a BODYDATA.DAT with the BIG6 key-type bytes patched in and an
arbitrary version label.  Works on the 6.02/6.03 style package:
    UFU container -> FDAT (ECB 512 B header + AES-CBC body) -> UDTRFIRM header
    -> 1024-byte framed records -> tar -> 0700_part_image/dev/nflasha15 (ext2)
    -> /lib/appFw.so
Everything is re-checksummed so the result stays internally consistent:
  * ext2 image bytes,
  * 0701_part_image_sum/part_image.sum crc32 for dev/nflasha15,
  * the 1024-byte record checksum of every touched record,
  * the UDTRFIRM header crc32 and version bytes,
  * the trailing DEND crc32.
The RSA signature is left as it is (it cannot be recomputed without Sony's key).
"""
import struct, zlib, hashlib, sys, os, time

try:                                     # either backend works; both give the same bytes
    from cryptography.hazmat.primitives.ciphers import Cipher as _JY_Cipher
    from cryptography.hazmat.primitives.ciphers import algorithms as _JY_alg
    from cryptography.hazmat.primitives.ciphers import modes as _JY_modes
    _BACKEND = "cryptography"
except ImportError:                      # pip install pycryptodomex
    from Cryptodome.Cipher import AES as _JY_AES
    _BACKEND = "pycryptodomex"


class _BlockStream:
    """update()/finalize() over a back end that only offers one-shot calls."""

    def __init__(self, cipher, direction):
        self._c, self._d = cipher, direction

    def update(self, data):
        return self._c.encrypt(bytes(data)) if self._d == "enc" else self._c.decrypt(bytes(data))

    def finalize(self):
        return b""


def aes_ecb(key, direction):
    if _BACKEND == "cryptography":
        c = _JY_Cipher(_JY_alg.AES(key), _JY_modes.ECB())
        return c.encryptor() if direction == "enc" else c.decryptor()
    return _BlockStream(_JY_AES.new(key, _JY_AES.MODE_ECB), direction)


def aes_cbc(key, iv, direction):
    if _BACKEND == "cryptography":
        c = _JY_Cipher(_JY_alg.AES(key), _JY_modes.CBC(iv))
        return c.encryptor() if direction == "enc" else c.decryptor()
    return _BlockStream(_JY_AES.new(key, _JY_AES.MODE_CBC, iv), direction)

KEY_AES = bytes.fromhex("E3B0C44298FC1C149AFBF4C8996FB924")
KEY_K8 = bytes.fromhex("434589432D319010F1132727353286CE4D7EDE8B9C4F7217A0E0226E0F0EDC69")

SRC = os.environ.get("BIG6_SRC", "BODYDATA_6.02.DAT")

# --- geometry of this package ------------------------------------------------
FDAT_HDR = 0x74          # offset of the >I length + b"FDAT"
PS_PAYLOAD = 0x5D2C200   # payload offset of 0700_part_image/dev/nflasha15 data
IMG_SIZE = 378580992
SUM_DATA = 0x2C72F400    # payload offset of 0701_part_image_sum/part_image.sum data
SUM_SIZE = 454
PATCH_IMG = (0x1193977C, 0x1193977D, 0x11939781)   # image offsets inside nflasha15
BIG6 = b"\x01\x01\x00\x00\x00\x01\x00\x00"          # stock x8 window -> BIG6
PATCH_VAL = (0x01, 0x01, 0x01)                      # 0x7c = HOME, 0x7d = key 0xe, 0x81 = key 0x13
CLAMP = 1020             # payload bytes per 1024-byte record


def p2p(q):
    """payload offset -> plaintext offset (records are 1020 bytes of payload)."""
    i, k = divmod(q, CLAMP)
    return i * 1024 + 4 + k


def record_of(q):
    return q // CLAMP


def crc32_payload(plain, q0, q1):
    """crc32 over a payload range without materialising it."""
    out = 0
    while q0 < q1:
        i = q0 // CLAMP
        base = i * CLAMP
        take = min(q1 - q0, CLAMP - (q0 - base))
        po = i * 1024 + 4 + (q0 - base)
        out = zlib.crc32(plain[po:po + take], out)
        q0 += take
    return out & 0xFFFFFFFF


def fix_records(plain, recs):
    for i in recs:
        po = i * 1024
        w = struct.unpack_from("<512H", plain, po)
        struct.pack_into("<H", plain, po, sum(w[1:]) & 0xFFFF)


def build(minor, out_path, patch=True, extra=()):
    t0 = time.time()
    print("[1] reading package ...")
    d = open(SRC, "rb").read()
    fln = struct.unpack_from(">I", d, FDAT_HDR)[0]
    if d[FDAT_HDR + 4:FDAT_HDR + 8] != b"FDAT":
        sys.exit("not an FDAT container")
    fdat = d[FDAT_HDR + 8:FDAT_HDR + 8 + fln]
    n = len(fdat)
    ct_end = n - 0x110
    iv = fdat[ct_end:ct_end + 16]
    sig_tail = fdat[ct_end:]                      # iv + 256-byte signature
    print("    fdat %d, iv %s" % (n, iv.hex()))

    print("[2] decrypting ...")
    plain = bytearray(aes_ecb(KEY_AES, "dec").update(fdat[:512]))
    dec = aes_cbc(KEY_K8, iv, "dec")
    step = 1 << 24
    for o in range(512, ct_end, step):
        plain += dec.update(fdat[o:min(o + step, ct_end)])
    plain += dec.finalize()
    del fdat, d
    assert len(plain) == n - 0x110, (len(plain), n)

    hdr = memoryview(plain)[4:4 + 1020]
    assert bytes(hdr[0:8]) == b"UDTRFIRM", "bad UDTRFIRM magic"
    assert zlib.crc32(bytes(hdr[12:512])) & 0xFFFFFFFF == \
        struct.unpack_from("<I", plain, 4 + 8)[0], "header crc mismatch on source"

    touched = set()
    if patch:
        print("[3] patching BIG6 bytes ...")
        for off, val in zip(PATCH_IMG, PATCH_VAL):
            q = PS_PAYLOAD + off
            if plain[p2p(q)] != 0:
                sys.exit("image offset 0x%X is not stock (0x%02X)" % (off, plain[p2p(q)]))
            plain[p2p(q)] = val
            touched.add(record_of(q))
        print("    patched at image offsets %s" % ", ".join("0x%X" % o for o in PATCH_IMG))
    if extra:
        print("[3b] applying %d extra byte-range patch(es) ..." % len(extra))
        for off, data in extra:
            data = bytes(data)
            for k, b in enumerate(data):
                q = PS_PAYLOAD + off + k
                plain[p2p(q)] = b
                touched.add(record_of(q))
            print("    0x%08X <- %s" % (off, data.hex(" ")))

    if patch or extra:
        print("[4] recomputing part_image.sum ...")
        new_crc = crc32_payload(plain, PS_PAYLOAD, PS_PAYLOAD + IMG_SIZE)
        cur = bytearray()
        for k in range(SUM_SIZE):
            cur.append(plain[p2p(SUM_DATA + k)])
        text = cur.decode("utf-8")
        old_row = [ln for ln in text.split("\n") if ln.endswith("dev/nflasha15,")][0]
        print("    old row: %s" % old_row)
        print("    computed crc32 now: %08x" % new_crc)
        lines = text.split("\n")
        hit = 0
        for idx, ln in enumerate(lines):
            if ln.endswith("dev/nflasha15,"):
                parts = ln.split(",")
                parts[1] = "%08x" % new_crc
                lines[idx] = ",".join(parts)
                hit += 1
        assert hit == 1, "nflasha15 row not found in part_image.sum"
        new_text = "\n".join(lines)
        assert len(new_text) == SUM_SIZE, (len(new_text), SUM_SIZE)
        nb = new_text.encode("utf-8")
        for k, b in enumerate(nb):
            q = SUM_DATA + k
            if plain[p2p(q)] != b:
                plain[p2p(q)] = b
            touched.add(record_of(q))
        print("    sum row updated, %d records touched so far" % len(touched))

    print("[5] version -> 6.%02d" % minor)
    vbefore = (plain[p2p(32)], plain[p2p(33)])
    plain[p2p(32)] = minor
    plain[p2p(33)] = 6
    touched.add(0)

    print("[6] header crc32 + record checksums ...")
    hcrc = crc32_payload(plain, 12, 512)
    struct.pack_into("<I", plain, p2p(8), hcrc)
    fix_records(plain, sorted(touched))

    print("[7] encrypting and writing %s ..." % out_path)
    head0 = d_head = None
    with open(SRC, "rb") as f:
        head0 = f.read(FDAT_HDR)
    enc_h = aes_ecb(KEY_AES, "enc").update(plain[:512])
    with open(out_path, "wb") as f:
        crc = 0
        f.write(head0); crc = zlib.crc32(head0, crc)
        pre = struct.pack(">I", n) + b"FDAT"
        f.write(pre); crc = zlib.crc32(pre, crc)
        f.write(enc_h); crc = zlib.crc32(enc_h, crc)
        enc = aes_cbc(KEY_K8, iv, "enc")
        step = 1 << 24
        body = memoryview(plain)[512:ct_end - 512 + 512]
        total = len(body)
        done = 0
        while done < total:
            chunk = bytes(body[done:done + step])
            out = enc.update(chunk)
            f.write(out); crc = zlib.crc32(out, crc)
            done += len(chunk)
            if done % (64 << 20) == 0:
                print("    %3d%%" % (100 * done // total))
        out = enc.finalize()
        f.write(out); crc = zlib.crc32(out, crc)
        f.write(sig_tail); crc = zlib.crc32(sig_tail, crc)
        dend = b"\x00\x00\x00\x04DEND" + struct.pack(">I", crc & 0xFFFFFFFF)
        f.write(dend)
    size = os.path.getsize(out_path)
    print("    done, %d bytes, %.1fs" % (size, time.time() - t0))
    print("    version bytes were %s -> 6.%02d" % (vbefore, minor))
    return out_path


if __name__ == "__main__":
    minor = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    out = sys.argv[2] if len(sys.argv) > 2 else \
        os.path.join(os.environ.get("BIG6_OUT", "."), "BODYDATA_6.%02d_BIG6.DAT" % minor)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    p = build(minor, out, patch=True)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    print("sha256", h)
