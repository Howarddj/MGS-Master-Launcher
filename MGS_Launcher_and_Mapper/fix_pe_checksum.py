"""Write a correct PE checksum into Windows executables.

PyInstaller leaves the PE header checksum at 0.  An invalid/zero checksum is
one of the signals some antivirus heuristics use, so this sets the real value.

Only the 4 checksum bytes in the PE header are changed; the rest of the file
(including PyInstaller's appended archive) is left exactly as it was.

Usage:  python fix_pe_checksum.py "file1.exe" "file2.exe" ...
Exit code 0 = all files OK, 1 = at least one file could not be processed.
"""
import struct
import sys
from array import array


def _locate_checksum_field(data):
    """Return the file offset of the CheckSum field in the optional header."""
    if len(data) < 0x40 or data[:2] != b'MZ':
        raise ValueError('not a PE file (missing MZ header)')
    e_lfanew = struct.unpack_from('<I', data, 0x3C)[0]
    if e_lfanew + 24 + 64 + 4 > len(data) or data[e_lfanew:e_lfanew + 4] != b'PE\0\0':
        raise ValueError('not a PE file (missing PE signature)')
    # PE signature (4) + COFF header (20) + 64 bytes into the optional header.
    # This offset is the same for PE32 and PE32+.
    return e_lfanew + 4 + 20 + 64


def compute_checksum(data, checksum_offset):
    """Standard PE checksum (same algorithm as imagehlp / pefile)."""
    padded = bytes(data)
    if len(padded) % 4:
        padded += b'\0' * (4 - len(padded) % 4)

    words = array('I')
    words.frombytes(padded)
    if sys.byteorder == 'big':          # PE files are little-endian
        words.byteswap()

    skip = checksum_offset // 4
    checksum = 0
    limit = 1 << 32
    for i, dword in enumerate(words):
        if i == skip:
            continue
        checksum += dword
        if checksum >= limit:
            checksum = (checksum & 0xFFFFFFFF) + (checksum >> 32)

    checksum = (checksum & 0xFFFF) + (checksum >> 16)
    checksum = checksum + (checksum >> 16)
    checksum &= 0xFFFF
    checksum += len(data)               # original length, not the padded one
    return checksum & 0xFFFFFFFF


def fix_file(path):
    with open(path, 'rb') as f:
        data = f.read()

    offset = _locate_checksum_field(data)
    old = struct.unpack_from('<I', data, offset)[0]
    new = compute_checksum(data, offset)

    # Optional cross-check against pefile (it is installed with PyInstaller).
    try:
        import pefile
        pe = pefile.PE(data=data, fast_load=True)
        ref = pe.generate_checksum()
        pe.close()
        if ref != new:
            raise RuntimeError('checksum mismatch vs pefile (%08X != %08X); '
                               'file left unchanged' % (new, ref))
    except ImportError:
        pass

    if old == new:
        print('OK (already correct): %s  checksum=0x%08X' % (path, new))
        return

    with open(path, 'r+b') as f:
        f.seek(offset)
        f.write(struct.pack('<I', new))

    # Verify by re-reading the file from disk.
    with open(path, 'rb') as f:
        check = f.read()
    stored = struct.unpack_from('<I', check, offset)[0]
    if stored != new or compute_checksum(check, offset) != stored:
        raise RuntimeError('verification failed after writing checksum')
    print('FIXED: %s  0x%08X -> 0x%08X' % (path, old, new))


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    failed = 0
    for path in argv:
        try:
            fix_file(path)
        except Exception as e:
            failed += 1
            print('ERROR: %s: %s: %s' % (path, type(e).__name__, e))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
