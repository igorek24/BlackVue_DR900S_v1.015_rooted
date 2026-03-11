# .sue Checksum Algorithm — BlackVue DR900S-2CH

## Overview

Every firmware component in the BlackVue DR900S update package is accompanied by a `.sue` file — a 12-byte integrity checksum. Both `main_app` and `new_upgrade` validate these checksums before accepting firmware updates.

The algorithm is identical to the DR750S (same polynomial, same three-stage computation) with two differences:
1. **Model string:** `900S2` (instead of `750S2`)
2. **Byte order:** Little-endian (instead of big-endian)

## Algorithm

The `.sue` file contains **three little-endian 32-bit unsigned integers** (12 bytes total):

```
Offset  Size  Description
0x00    4     CRC32 of the entire firmware file (little-endian)
0x04    4     CRC32 of model string using [0] as chained init (little-endian)
0x08    4     CRC32 of [0] as LE bytes using [1] as chained init (little-endian)
```

### CRC32 Variant

Custom polynomial (not the standard CRC32):

```
Polynomial: 0xC385B254
```

Lookup table generation (standard reflected CRC32 method):

```python
poly = 0xC385B254
table = []
for i in range(256):
    val = i
    for j in range(8):
        if val & 1:
            val = (val >> 1) ^ poly
        else:
            val >>= 1
    table.append(val)
```

### CRC Function

```python
def crc32(data, prev=0):
    crc = prev ^ 0xFFFFFFFF     # Init: bitwise NOT of previous CRC
    for byte in data:
        crc = table[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF     # Finalize: bitwise NOT
```

### Three-Stage Computation

```
Stage 1: file_crc   = CRC32(entire_file_data)
Stage 2: model_crc  = CRC32("900S2", prev=file_crc)
Stage 3: final_crc  = CRC32(file_crc_as_LE_bytes, prev=model_crc)
```

**Model string:** `900S2` (5 bytes, ASCII, no null terminator)

### .sue File Format (DR900S)

```
Bytes 0-3:   file_crc   (LITTLE-endian uint32)
Bytes 4-7:   model_crc  (LITTLE-endian uint32)
Bytes 8-11:  final_crc  (LITTLE-endian uint32)
```

**Note:** The DR750S uses big-endian encoding. The DR900S uses little-endian. The `new_upgrade` binary is identical (same 104,924 bytes), so the endianness difference is likely determined by the model type parameter passed to the verification function.

## Verification

Verified against all 5 firmware components (all little-endian):

```
patch_DR900S.bin:  sue=955d275a35f55d8d708f6353  MATCH (LE)
boot_DR900S:       sue=0be31c0018a357455b0b5212  MATCH (LE)
uImage_DR900S:     sue=207e52342ab8e4921b01f748  MATCH (LE)
media_DR900S.bin:  sue=cacd8fa0df3d540f39b1f8ac  MATCH (LE)
new_upgrade:       sue=d53345ac35015dfc30d131ff  MATCH (LE)
```

## Comparison with DR750S

| Aspect | DR750S | DR900S |
|---|---|---|
| Polynomial | 0xC385B254 | 0xC385B254 (same) |
| Model string | `750S2` | `900S2` |
| .sue byte order | Big-endian | **Little-endian** |
| CRC algorithm | Identical | Identical |
| Chaining logic | Identical | Identical |
| new_upgrade binary | 104,924 bytes | 104,924 bytes (same) |

## Usage

```bash
# Generate .sue for a modified firmware file
python3 tools/generate_sue.py patch_DR900S.bin patch_DR900S.bin.sue

# Output:
# Generated patch_DR900S.bin.sue: 86c9afad1073f08448e740eb
#   CRC32:  0xadafc986
#   Model:  0x84f07310
#   Final:  0xeb40e748
```

## Security Implications

The .sue checksum system provides **integrity verification but not authentication**:

- The algorithm is fully deterministic with no secret key
- Anyone who knows the polynomial (0xC385B254) and model string (900S2) can generate valid checksums
- This enables custom firmware modifications with valid integrity checks
- A cryptographic signature (RSA/ECDSA) would provide actual tamper resistance
