# -*- coding: utf-8 -*-
"""极简 AES-128 实现（ECB / PKCS7），用于 AJ-Captcha 的 secretKey 加密。
不依赖任何第三方库（机器上装不了 pycryptodome 时的兜底实现）。
"""
import base64

# ---------- S 盒：由 GF(2^8) 乘法逆元 + 仿射变换生成，避免手抄出错 ----------
def _gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p & 0xFF


def _rotl8(x, s):
    return ((x << s) | (x >> (8 - s))) & 0xFF


def _build_sbox():
    inv = [0] * 256
    for i in range(1, 256):
        for j in range(1, 256):
            if _gmul(i, j) == 1:
                inv[i] = j
                break
    sbox = [0] * 256
    for i in range(256):
        c = inv[i]
        sbox[i] = c ^ _rotl8(c, 1) ^ _rotl8(c, 2) ^ _rotl8(c, 3) ^ _rotl8(c, 4) ^ 0x63
    return sbox


SBOX = _build_sbox()
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _expand_key(key):
    """AES-128 密钥扩展 -> 11 个 16 字节轮密钥"""
    words = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(words[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [SBOX[b] for b in temp]
            temp[0] ^= RCON[i // 4 - 1]
        words.append([words[i - 4][j] ^ temp[j] for j in range(4)])
    rounds = []
    for r in range(11):
        blk = []
        for c in range(4):
            blk.extend(words[4 * r + c])
        rounds.append(blk)
    return rounds


def _encrypt_block(block, rounds):
    state = list(block)
    state = [state[i] ^ rounds[0][i] for i in range(16)]           # AddRoundKey

    def xtime(a):
        a <<= 1
        if a & 0x100:
            a = (a ^ 0x1B) & 0xFF
        return a

    for rnd in range(1, 11):
        state = [SBOX[b] for b in state]                            # SubBytes
        # ShiftRows（列优先存储）
        state = [
            state[0], state[5], state[10], state[15],
            state[4], state[9], state[14], state[3],
            state[8], state[13], state[2], state[7],
            state[12], state[1], state[6], state[11],
        ]
        if rnd != 10:                                               # MixColumns
            new = [0] * 16
            for c in range(4):
                col = state[4 * c:4 * c + 4]
                a0, a1, a2, a3 = col
                new[4 * c + 0] = xtime(a0) ^ (xtime(a1) ^ a1) ^ a2 ^ a3
                new[4 * c + 1] = a0 ^ xtime(a1) ^ (xtime(a2) ^ a2) ^ a3
                new[4 * c + 2] = a0 ^ a1 ^ xtime(a2) ^ (xtime(a3) ^ a3)
                new[4 * c + 3] = (xtime(a0) ^ a0) ^ a1 ^ a2 ^ xtime(a3)
            state = new
        state = [state[i] ^ rounds[rnd][i] for i in range(16)]      # AddRoundKey
    return bytes(state)


def aes_ecb_encrypt(key: bytes, data: bytes) -> bytes:
    rounds = _expand_key(key)
    out = bytearray()
    for i in range(0, len(data), 16):
        out.extend(_encrypt_block(data[i:i + 16], rounds))
    return bytes(out)


def pkcs7_pad(data: bytes) -> bytes:
    n = 16 - (len(data) % 16)
    return data + bytes([n]) * n


def aes_encrypt_b64(text: str, secret_key: str) -> str:
    """AJ-Captcha 前端同款：AES/ECB/PKCS7，结果 base64"""
    key = secret_key.encode('utf-8')
    if len(key) < 16:
        key = key.ljust(16, b'\0')
    elif len(key) > 16:
        key = key[:16]
    ct = aes_ecb_encrypt(key, pkcs7_pad(text.encode('utf-8')))
    return base64.b64encode(ct).decode()


if __name__ == '__main__':
    # FIPS-197 官方测试向量
    k = bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c')
    p = bytes.fromhex('3243f6a8885a308d313198a2e0370734')
    c = aes_ecb_encrypt(k, p).hex()
    assert c == '3925841d02dc09fbdc118597196a0b32', c
    print('AES self-test OK:', c)
