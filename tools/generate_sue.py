#!/usr/bin/env python3
"""
Generate .sue checksum files for BlackVue DR900S firmware components.

The .sue format contains three CRC32 values using a custom polynomial (0xC385B254)
chained with the model identifier string "900S2".

Usage:
    python3 generate_sue.py <input_file> <output_sue>
    python3 generate_sue.py patch_DR900S.bin patch_DR900S.bin.sue

Note: DR900S uses LITTLE-ENDIAN .sue encoding (unlike DR750S which uses big-endian).
"""

import struct
import sys
import os

# Custom CRC32 polynomial (reverse-engineered from new_upgrade binary)
POLY = 0xC385B254

# Build the 256-entry CRC lookup table (reflected/LSB-first method)
TABLE = []
for i in range(256):
    val = i
    for j in range(8):
        if val & 1:
            val = (val >> 1) ^ POLY
        else:
            val >>= 1
    TABLE.append(val)


def crc32(data, prev=0):
    """
    Compute CRC32 with custom polynomial 0xC385B254.

    Args:
        data: bytes to checksum
        prev: previous CRC value for chaining (0 for first call)

    Returns:
        32-bit unsigned CRC value
    """
    crc = prev ^ 0xFFFFFFFF
    for b in data:
        crc = TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def generate_sue(data, model=b'900S2'):
    """
    Generate a 12-byte .sue checksum for firmware data.

    Three-stage computation:
        1. file_crc  = CRC32(file_data)
        2. model_crc = CRC32(model_string, chained from file_crc)
        3. final_crc = CRC32(file_crc as LE bytes, chained from model_crc)

    Returns:
        12 bytes (3x little-endian uint32)
    """
    file_crc = crc32(data)
    model_crc = crc32(model, file_crc)
    final_crc = crc32(struct.pack('<I', file_crc), model_crc)
    # DR900S uses little-endian encoding in .sue files
    return struct.pack('<III', file_crc, model_crc, final_crc)


def main():
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <input_file> <output_sue>")
        print(f"Example: {sys.argv[0]} patch_DR900S.bin patch_DR900S.bin.sue")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2]

    if not os.path.exists(input_path):
        print(f"Error: {input_path} not found")
        sys.exit(1)

    with open(input_path, 'rb') as f:
        data = f.read()

    sue = generate_sue(data)

    with open(output_path, 'wb') as f:
        f.write(sue)

    file_crc, model_crc, final_crc = struct.unpack('<III', sue)
    print(f"Generated {output_path}: {sue.hex()}")
    print(f"  CRC32:  0x{file_crc:08x}")
    print(f"  Model:  0x{model_crc:08x}")
    print(f"  Final:  0x{final_crc:08x}")


if __name__ == '__main__':
    main()
