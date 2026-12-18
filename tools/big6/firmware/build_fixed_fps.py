# -*- coding: utf-8 -*-
"""Build the E9 (6.07) BIG6 + Fixed-mode FPS package.

This is the build source for:
  BODYDATA_BIG6_E9_v6.07.DAT
  sha256 3672acebf214b30e297d840336de188c858b69a3ae4bfe44fe6cb368eab3dfc7
  size   757,480,856 bytes

On top of build_big6_pkg.py's three BIG6 bytes, this package adds the Fixed-mode
FPS redirect.  Two image-level extras are applied inside nflasha15/dev/nflasha15:

  * appFw.so 0x2401EDC (image 0x0FC8EADC), 4 bytes:
        bl 0x23fff10   ->   bl 0x50BC5C8
  * appFw.so 0x50BC5C8 (image 0x12AF35C8), 52-byte thunk in the R-X LOAD0 page
    padding before LOAD1 (the same cave used by E8):

        50bc5c8: adrp x9, #0x8002000
        50bc5cc: ldr  w10, [x9, #0xe68]      ; exposure_mode (9 = normal movie / Fixed)
        50bc5d0: cmp  w10, #9
        50bc5d4: b.ne 0x50bc5f8
        50bc5d8: ldr  w11, [x1]
        50bc5dc: cmp  w11, #0x91             ; S&Q frame-rate page passed by BIG6 FPS tile
        50bc5e0: b.ne 0x50bc5f8
        50bc5e4: mov  w11, #0x2ed            ; record-frame-rate page (scr7220_0003)
        50bc5e8: str  w11, [x1]
        50bc5ec: adrp x12, #0x7fe6000
        50bc5f0: mov  w13, #0x27             ; guide model for the record-frame-rate item
        50bc5f4: str  w13, [x12, #0xc60]     ; *(appFw base + 0x7fe6c60) = 0x27
        50bc5f8: b    0x23fff10              ; tail branch to open_screen

The model store is required: opening screen 0x2ed alone shows the right title but
an empty option list; setting model 0x7fe6c60 to 0x27 populates it.  Variable
mode (exposure_mode 0x0e) never takes the branch and keeps the S&Q page 0x91.

Usage (from any directory):
    set BIG6_SRC=C:\path\to\BODYDATA_6.02.DAT
    python build_fixed_fps.py C:\path\to\BODYDATA_BIG6_E9_v6.07.DAT

Dependency: same as build_big6_pkg.py (cryptography or pycryptodomex).
"""
import argparse
import hashlib
import importlib.util
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDER = HERE / "build_big6_pkg.py"

THUNK = bytes.fromhex(
    "297a01d02a694eb95f250071210100542b0040b97f450271c1000054"
    "ab5d80522b0000b94c7901d0ed0480528d610cb9460e4d17"
)
CALL_PATCH = bytes.fromhex("bbe9b294")  # bl 0x50bc5c8 at 0x2401edc

EXTRA = [
    (0x0FC8EADC, CALL_PATCH),
    (0x12AF35C8, THUNK),
]


def load_builder(source):
    """Import build_big6_pkg.py with BIG6_SRC fixed before import."""
    os.environ["BIG6_SRC"] = str(source)
    spec = importlib.util.spec_from_file_location("big6_build_big6_pkg", str(BUILDER))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def decrypt_full(m, path):
    with open(path, "rb") as f:
        f.seek(m.FDAT_HDR)
        fln = struct.unpack(">I", f.read(4))[0]
        assert f.read(4) == b"FDAT"
        fdat = f.read(fln)
    n = len(fdat)
    ct_end = n - 0x110
    iv = fdat[ct_end:ct_end + 16]
    plain = bytearray(m.aes_ecb(m.KEY_AES, "dec").update(fdat[:512]))
    dec = m.aes_cbc(m.KEY_K8, iv, "dec")
    step = 1 << 24
    for o in range(512, ct_end, step):
        plain += dec.update(fdat[o:min(o + step, ct_end)])
    plain += dec.finalize()
    return plain


def verify(m, path, minor):
    plain = decrypt_full(m, path)
    ok = True

    def img(off, n):
        return bytes(plain[m.p2p(m.PS_PAYLOAD + off + k)] for k in range(n))

    got = img(0x0FC8EADC, 4)
    ok &= got == CALL_PATCH
    print("  call patch  -> %s %s" % (got.hex(), "OK" if got == CALL_PATCH else "MISMATCH"))
    got = img(0x12AF35C8, len(THUNK))
    ok &= got == THUNK
    print("  thunk       -> %s... %s" % (got.hex()[:32], "OK" if got == THUNK else "MISMATCH"))
    for off, val in zip(m.PATCH_IMG, m.PATCH_VAL):
        gotb = plain[m.p2p(m.PS_PAYLOAD + off)]
        ok &= gotb == val
        print("  BIG6 0x%08X -> %02x %s" % (off, gotb, "OK" if gotb == val else "MISMATCH"))
    ver = (plain[m.p2p(33)], plain[m.p2p(32)])
    want = (6, minor)
    ok &= ver == want
    print("  version     -> %d.%02d %s" % (ver[0], ver[1], "OK" if ver == want else "MISMATCH"))
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build E9 (6.07) BIG6 + Fixed-mode FPS package")
    ap.add_argument("out", help="output BODYDATA.DAT path")
    ap.add_argument("--source", default=os.environ.get("BIG6_SRC", "BODYDATA_6.02.DAT"),
                    help="source BODYDATA_6.02.DAT (default: $BIG6_SRC or ./BODYDATA_6.02.DAT)")
    ap.add_argument("--minor", type=int, default=7, help="version minor (default 7 -> 6.07)")
    args = ap.parse_args(argv)

    out = Path(args.out)
    src = Path(args.source)
    if not src.is_file():
        ap.error("source package not found: %s" % src)
    out.parent.mkdir(parents=True, exist_ok=True)

    m = load_builder(src)
    print("=" * 70)
    print("building", out, "version 6.%02d" % args.minor)
    m.build(args.minor, str(out), patch=True, extra=EXTRA)
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    print("sha256", h, "size", out.stat().st_size)
    print("verify:")
    ok = verify(m, str(out), args.minor)
    print("  RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
