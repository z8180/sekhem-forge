#!/usr/bin/env python3
"""Encrypted export/import of PRIVATE data (stdlib only, no installs; works on Termux, Linux, macOS, WSL).
  vault.py export --src DIR --out FILE.sfv      (asks for the passphrase, hidden)
  vault.py import --file FILE.sfv --dest DIR
  vault.py selftest
Format: magic | salt(16) | nonce(16) | ciphertext | tag(32).
KDF: scrypt (n=2^15, r=8, p=1) -> 64 bytes: 32 enc key, 32 MAC key. Cipher: HMAC-SHA256 in counter mode as a keystream (PRF-CTR).
Integrity: HMAC-SHA256 over everything before the tag, checked (constant time) BEFORE anything is decrypted or written.
Payload: a tar.gz of the directory. Honest limit: this is a small, readable construction built from standard primitives, NOT an audited
product. For the highest assurance use `gpg -c --cipher-algo AES256` on the same tar file instead. The passphrase is never stored:
if it is lost, the data is gone."""
import getpass, hashlib, hmac, io, os, struct, sys, tarfile

MAGIC = b'SFV1'


def _keys(pw, salt):
    k = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=64)
    return k[:32], k[32:]


def _stream(ek, nonce, n):
    out, i = bytearray(), 0
    while len(out) < n:
        out += hmac.new(ek, nonce + struct.pack('>Q', i), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def seal(data, pw):
    salt, nonce = os.urandom(16), os.urandom(16)
    ek, mk = _keys(pw, salt)
    ct = bytes(a ^ b for a, b in zip(data, _stream(ek, nonce, len(data))))
    head = MAGIC + salt + nonce + ct
    return head + hmac.new(mk, head, hashlib.sha256).digest()


def unseal(blob, pw):
    if len(blob) < 4 + 16 + 16 + 32 or blob[:4] != MAGIC:
        raise ValueError('not a Sekhem vault file')
    salt, nonce, ct, tag = blob[4:20], blob[20:36], blob[36:-32], blob[-32:]
    ek, mk = _keys(pw, salt)
    if not hmac.compare_digest(hmac.new(mk, blob[:-32], hashlib.sha256).digest(), tag):
        raise ValueError('wrong passphrase or the file was modified')
    return bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct))))


def pack(src):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode='w:gz') as t:
        t.add(src, arcname='.')
    return b.getvalue()


def unpack(data, dest):
    os.makedirs(dest, exist_ok=True)
    root = os.path.realpath(dest)
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as t:
        for m in t.getmembers():
            p = os.path.realpath(os.path.join(dest, m.name))
            if not (p == root or p.startswith(root + os.sep)) or m.issym() or m.islnk() or m.isdev():
                raise ValueError(f'unsafe path in archive: {m.name}')
        t.extractall(dest)


def selftest():
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'src', 'sub'))
    open(os.path.join(d, 'src', 'a.txt'), 'w').write('secret-a')
    open(os.path.join(d, 'src', 'sub', 'b.bin'), 'wb').write(os.urandom(300000))
    blob = seal(pack(os.path.join(d, 'src')), 'correct horse')
    unpack(unseal(blob, 'correct horse'), os.path.join(d, 'out'))
    assert open(os.path.join(d, 'out', 'a.txt')).read() == 'secret-a'
    assert open(os.path.join(d, 'out', 'sub', 'b.bin'), 'rb').read() == open(os.path.join(d, 'src', 'sub', 'b.bin'), 'rb').read()
    assert b'secret-a' not in blob
    for bad in (lambda: unseal(blob, 'wrong'), lambda: unseal(blob[:50] + bytes([blob[50] ^ 1]) + blob[51:], 'correct horse')):
        try:
            bad()
            raise SystemExit('selftest FAILED: tampering or wrong passphrase accepted')
        except ValueError:
            pass
    assert seal(b'x', 'p') != seal(b'x', 'p')
    print('vault selftest OK (roundtrip, wrong passphrase rejected, tamper rejected, salted)')


def main():
    a = sys.argv
    if len(a) < 2 or a[1] not in ('export', 'import', 'selftest'):
        sys.exit(__doc__)
    g = lambda k: a[a.index(k) + 1]
    if a[1] == 'selftest':
        return selftest()
    if a[1] == 'export':
        pw = getpass.getpass('Passphrase (hidden): ')
        if pw != getpass.getpass('Repeat: ') or len(pw) < 12:
            sys.exit('passphrases differ or shorter than 12 characters')
        open(g('--out'), 'wb').write(seal(pack(g('--src')), pw))
        print('written', g('--out'))
    else:
        data = unseal(open(g('--file'), 'rb').read(), getpass.getpass('Passphrase (hidden): '))
        unpack(data, g('--dest'))
        print('restored into', g('--dest'))


if __name__ == '__main__':
    main()
