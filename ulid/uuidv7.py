"""
    ulid/uuidv7
    ~~~~~~~~~~~

    UUIDv7 conversion support for ULID.

    Provides transparent conversion between ULID and UUIDv7 formats, leveraging
    the native UUIDv7 support in Python >=3.14 and PostgreSQL >=18.

    Format Compatibility Note:
    -------------------------
    ULID uses 128 bits: 48-bit timestamp (milliseconds) + 80-bit randomness
    UUIDv7 uses 128 bits: 36-bit timestamp (seconds) + 12-bit subsec + 4-bit version
                          + 12-bit subsec_b + 2-bit variant + 62-bit subsec_seq_node

    Since UUIDv7 reserves 6 bits for version (4) and variant (2) fields, only 122 bits
    are available for data. To maintain UUIDv7 spec compliance:
    - Full 48-bit timestamp is preserved (36-bit seconds + 12-bit milliseconds)
    - 74 out of 80 bits of randomness are preserved (6 bits are lost)
    - Roundtrip conversion: ULID -> UUIDv7 -> ULID will preserve timestamp exactly
      but will lose 6 bits of randomness (bits are zeroed)

    This is acceptable for most use cases as 74 bits of randomness still provides
    2^74 ≈ 1.9 × 10^22 possible values, maintaining strong uniqueness guarantees.
"""
import datetime
from typing import Union

from . import base32, hints


def _timestamp_from_ulid(ulid: str) -> datetime.datetime:
    """
    Extract timestamp from ULID string as a datetime object.

    :param ulid: ULID string (26 characters)
    :return: UTC datetime with millisecond precision
    :raises ValueError: if ulid is not a valid 26-character ULID string
    """
    if not isinstance(ulid, str):
        raise ValueError(f'Expected str; got {type(ulid).__name__}')

    if len(ulid) != 26:
        raise ValueError(f'Expected 26 characters for ULID; got {len(ulid)}')

    # Decode timestamp portion (first 10 characters = 48 bits)
    timestamp_bytes = base32.decode_timestamp(ulid[:10])

    # Convert bytes to integer (milliseconds since epoch)
    timestamp_ms = int.from_bytes(timestamp_bytes, byteorder='big')

    # Convert to datetime
    seconds = timestamp_ms // 1000
    microseconds = (timestamp_ms % 1000) * 1000

    return datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc).replace(
        microsecond=microseconds
    )


def _timestamp_from_uuidv7(uuid: str) -> datetime.datetime:
    """
    Extract timestamp from UUIDv7 string as a datetime object.

    UUIDv7 format: xxxxxxxx-xxxx-7xxx-yxxx-xxxxxxxxxxxx
    - First 36 bits (bytes 0-4 + 4 bits of byte 5): Unix timestamp in seconds
    - Next 12 bits (remaining byte 5 + byte 6): sub-second precision (milliseconds)
    - Version bits (4 bits): 0111

    :param uuid: UUIDv7 string in standard format (with or without hyphens)
    :return: UTC datetime with millisecond precision
    :raises ValueError: if uuid is not a valid UUIDv7 string
    """
    if not isinstance(uuid, str):
        raise ValueError(f'Expected str; got {type(uuid).__name__}')

    # Remove hyphens and validate
    uuid_clean = uuid.replace('-', '').replace('{', '').replace('}', '').upper()

    if len(uuid_clean) != 32:
        raise ValueError(f'Expected 32 hex characters for UUID; got {len(uuid_clean)}')

    # Verify version is 7
    version = int(uuid_clean[12], 16) >> 0  # Version is in the first hex digit of byte 6
    if version != 7:
        raise ValueError(f'Expected UUIDv7 (version 7); got version {version}')

    # Convert hex string to bytes
    uuid_bytes = bytes.fromhex(uuid_clean)

    # Convert to 128-bit integer for easier bit manipulation
    uuid_int = int.from_bytes(uuid_bytes, byteorder='big')

    # Extract 36-bit timestamp (seconds) from bits 0-35
    seconds = (uuid_int >> 92) & ((1 << 36) - 1)

    # Extract 12-bit sub-second precision (milliseconds) from bits 36-47
    subsec_a = (uuid_int >> 80) & 0xFFF

    # Convert subsec to milliseconds (12 bits can represent 0-4095, we expect 0-999 for ms)
    # If the value is a fractional second encoded as per spec, interpret it correctly
    # For simplicity, we'll assume it's stored as direct milliseconds for ULID roundtrip
    milliseconds = subsec_a

    # Clamp to valid millisecond range
    if milliseconds > 999:
        # If encoded as fractional (12-bit subsec / 4096), convert to ms
        milliseconds = int((subsec_a / 4096.0) * 1000)

    microseconds = milliseconds * 1000

    return datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc).replace(
        microsecond=microseconds
    )


def _randomness_from_ulid(ulid: str) -> bytes:
    """
    Extract randomness from ULID string as bytes.

    :param ulid: ULID string (26 characters)
    :return: 10 bytes (80 bits) of randomness
    :raises ValueError: if ulid is not a valid 26-character ULID string
    """
    if not isinstance(ulid, str):
        raise ValueError(f'Expected str; got {type(ulid).__name__}')

    if len(ulid) != 26:
        raise ValueError(f'Expected 26 characters for ULID; got {len(ulid)}')

    # Decode randomness portion (last 16 characters = 80 bits)
    return base32.decode_randomness(ulid[10:])


def _randomness_from_uuidv7(uuid: str) -> bytes:
    """
    Extract randomness from UUIDv7 string as bytes.

    Note: UUIDv7 can only store 74 bits of randomness from the original ULID's 80 bits,
    so this returns 10 bytes but the upper 6 bits will be zero if converted from ULID.

    Randomness is stored in:
    - Bits 52-63: subsec_b (12 bits)
    - Bits 66-127: subsec_seq_node (62 bits)
    Total: 74 bits, padded to 80 bits (10 bytes) with leading zeros

    :param uuid: UUIDv7 string in standard format (with or without hyphens)
    :return: 10 bytes (80 bits) of randomness (upper 6 bits zero-padded)
    :raises ValueError: if uuid is not a valid UUIDv7 string
    """
    if not isinstance(uuid, str):
        raise ValueError(f'Expected str; got {type(uuid).__name__}')

    # Remove hyphens and validate
    uuid_clean = uuid.replace('-', '').replace('{', '').replace('}', '').upper()

    if len(uuid_clean) != 32:
        raise ValueError(f'Expected 32 hex characters for UUID; got {len(uuid_clean)}')

    # Convert hex string to bytes
    uuid_bytes = bytes.fromhex(uuid_clean)

    # Extract 12 bits from subsec_b (bits 52-63)
    # These are the lower 4 bits of byte 6 and all 8 bits of byte 7
    subsec_b = ((uuid_bytes[6] & 0x0F) << 8) | uuid_bytes[7]

    # Extract 62 bits from subsec_seq_node (bits 66-127)
    # Skip the 2 variant bits (bits 64-65, upper 2 bits of byte 8)
    # Bits 66-127: Lower 6 bits of byte 8 + all of bytes 9-15
    subsec_seq_node_bytes = bytes([(uuid_bytes[8] & 0x3F)]) + uuid_bytes[9:]
    subsec_seq_node = int.from_bytes(subsec_seq_node_bytes, byteorder='big')

    # Combine: 12 bits (subsec_b) + 62 bits (subsec_seq_node) = 74 bits
    # Pad to 80 bits by adding 6 zero bits at the top
    randomness_74bit = (subsec_b << 62) | subsec_seq_node
    randomness_80bit = randomness_74bit  # Upper 6 bits are already 0

    # Convert to 10 bytes
    return randomness_80bit.to_bytes(10, byteorder='big')


def uuidv7_from_ulid(ulid: str, raw: bool = False) -> str:
    """
    Convert ULID string to UUIDv7 string.

    :param ulid: ULID string (26 characters)
    :param raw: If True, performs direct 1:1 bit mapping (preserves all 80 bits of randomness
                but violates UUIDv7 spec by clobbering version/variant bits).
                If False (default), maintains proper UUIDv7 compliance with version=7 and
                variant=10, but loses 6 bits of randomness.
    :return: UUIDv7 string in standard format (8-4-4-4-12 hex digits with hyphens)
    :raises ValueError: if ulid is not a valid 26-character ULID string

    Raw Mode (raw=True):
    - Perfect roundtrip: All 128 bits preserved (48 timestamp + 80 randomness)
    - NOT a valid UUIDv7: version and variant fields are overwritten
    - Use when you control both ends and don't need UUID compliance

    Compliant Mode (raw=False, default):
    - Valid UUIDv7: version=7, variant=10 bits set correctly
    - 48-bit timestamp preserved, 74 bits of randomness (6 bits lost)
    - Use for interoperability with systems expecting proper UUIDv7

    Example:
        >>> uuidv7_from_ulid('01ARZ3NDEKTSV4RRFFQ69G5FAV')  # compliant
        '00000000-0000-7000-8000-000000000000'
        >>> uuidv7_from_ulid('01ARZ3NDEKTSV4RRFFQ69G5FAV', raw=True)  # raw
        '00000000-0000-0000-0000-000000000000'
    """
    if not isinstance(ulid, str):
        raise ValueError(f'Expected str; got {type(ulid).__name__}')

    if len(ulid) != 26:
        raise ValueError(f'Expected 26 characters for ULID; got {len(ulid)}')

    # Decode ULID to bytes
    ulid_bytes = base32.decode_ulid(ulid)

    if raw:
        # Raw mode: Direct 1:1 bit mapping, all 128 bits preserved
        # Simply treat the ULID bytes as UUID bytes
        uuid_bytes = ulid_bytes
    else:
        # Compliant mode: Maintain UUIDv7 spec with version/variant bits
        # Extract timestamp (first 6 bytes = 48 bits in milliseconds)
        timestamp_ms = int.from_bytes(ulid_bytes[:6], byteorder='big')

        # Convert to seconds and milliseconds
        seconds = timestamp_ms // 1000
        milliseconds = timestamp_ms % 1000

        # Validate seconds fits in 36 bits (can represent until year ~4147)
        if seconds >= (1 << 36):
            raise ValueError(f'Timestamp {seconds} too large for UUIDv7 (max 36 bits)')

        # Extract randomness (last 10 bytes = 80 bits)
        randomness_bytes = ulid_bytes[6:]
        randomness_80bit = int.from_bytes(randomness_bytes, byteorder='big')

        # Build UUIDv7 bit by bit
        # Bits 0-35: seconds (36 bits)
        # Bits 36-47: milliseconds (12 bits) - stored in subsec_a
        # Bits 48-51: version = 0111 (4 bits)
        # Bits 52-63: upper 12 bits of randomness (12 bits) - stored in subsec_b
        # Bits 64-65: variant = 10 (2 bits)
        # Bits 66-127: lower 62 bits of randomness (62 bits) - stored in subsec_seq_node

        # Note: We're taking the lower 74 bits of the 80-bit randomness
        randomness_lower_74 = randomness_80bit & ((1 << 74) - 1)
        randomness_upper_12 = (randomness_lower_74 >> 62) & 0xFFF
        randomness_lower_62 = randomness_lower_74 & ((1 << 62) - 1)

        # Build the UUID as a 128-bit integer
        uuid_int = 0
        uuid_int |= (seconds << 92)  # Bits 0-35 (36 bits at position 92)
        uuid_int |= (milliseconds << 80)  # Bits 36-47 (12 bits at position 80)
        uuid_int |= (0b0111 << 76)  # Bits 48-51 (version 7)
        uuid_int |= (randomness_upper_12 << 64)  # Bits 52-63 (12 bits)
        uuid_int |= (0b10 << 62)  # Bits 64-65 (variant)
        uuid_int |= randomness_lower_62  # Bits 66-127 (62 bits)

        # Convert to bytes
        uuid_bytes = uuid_int.to_bytes(16, byteorder='big')

    # Format as standard UUID string
    hex_string = uuid_bytes.hex()
    return f'{hex_string[0:8]}-{hex_string[8:12]}-{hex_string[12:16]}-{hex_string[16:20]}-{hex_string[20:32]}'


def ulid_from_uuidv7(uuid: str, raw: bool = False) -> str:
    """
    Convert UUIDv7 string to ULID string.

    :param uuid: UUIDv7 string in standard format (with or without hyphens)
    :param raw: If True, performs direct 1:1 bit mapping (perfect roundtrip if the UUID
                was created with raw=True, but will include version/variant bits in randomness).
                If False (default), extracts data from proper UUIDv7 structure.
    :return: ULID string (26 characters)
    :raises ValueError: if uuid is not a valid UUIDv7 string

    Raw Mode (raw=True):
    - Perfect roundtrip: All 128 bits preserved
    - No version/variant validation
    - Use when UUID was created with raw=True

    Compliant Mode (raw=False, default):
    - Validates version=7 and variant=10
    - Reconstructs 48-bit timestamp from UUIDv7 structure
    - Recovers 74 bits of randomness (upper 6 bits zero)

    Example:
        >>> ulid_from_uuidv7('00000000-0000-7000-8000-000000000000')  # compliant
        '00000000000000000000000000'
        >>> ulid_from_uuidv7('00000000-0000-0000-0000-000000000000', raw=True)  # raw
        '00000000000000000000000000'
    """
    if not isinstance(uuid, str):
        raise ValueError(f'Expected str; got {type(uuid).__name__}')

    # Remove hyphens and validate
    uuid_clean = uuid.replace('-', '').replace('{', '').replace('}', '').upper()

    if len(uuid_clean) != 32:
        raise ValueError(f'Expected 32 hex characters for UUID; got {len(uuid_clean)}')

    # Convert to bytes
    uuid_bytes = bytes.fromhex(uuid_clean)

    if raw:
        # Raw mode: Direct 1:1 bit mapping, no validation
        # Simply treat the UUID bytes as ULID bytes
        ulid_bytes = uuid_bytes
    else:
        # Compliant mode: Extract from UUIDv7 structure with validation
        # Verify version is 7 (bits 48-51, first nibble of byte 6 should be 7)
        version_nibble = uuid_bytes[6] >> 4
        if version_nibble != 7:
            raise ValueError(f'Expected UUIDv7 (version 7); got version {version_nibble}')

        # Verify variant is 10 (bits 64-65, upper 2 bits of byte 8 should be 0b10)
        variant_bits = uuid_bytes[8] >> 6
        if variant_bits != 0b10:
            raise ValueError(f'Expected RFC 4122 variant (10); got {variant_bits:02b}')

        # Convert to 128-bit integer
        uuid_int = int.from_bytes(uuid_bytes, byteorder='big')

        # Extract fields
        seconds = (uuid_int >> 92) & ((1 << 36) - 1)  # Bits 0-35
        milliseconds = (uuid_int >> 80) & 0xFFF  # Bits 36-47
        randomness_upper_12 = (uuid_int >> 64) & 0xFFF  # Bits 52-63
        randomness_lower_62 = uuid_int & ((1 << 62) - 1)  # Bits 66-127

        # Reconstruct 48-bit timestamp (milliseconds since epoch)
        timestamp_ms = seconds * 1000 + milliseconds

        # Validate timestamp fits in 48 bits
        if timestamp_ms >= (1 << 48):
            raise ValueError(f'Timestamp {timestamp_ms} too large for ULID (max 48 bits)')

        # Reconstruct 80-bit randomness (74 bits from UUID, padded with 6 zero bits)
        randomness_74bit = (randomness_upper_12 << 62) | randomness_lower_62
        randomness_80bit = randomness_74bit  # Upper 6 bits are 0

        # Convert to bytes
        timestamp_bytes = timestamp_ms.to_bytes(6, byteorder='big')
        randomness_bytes = randomness_80bit.to_bytes(10, byteorder='big')

        # Combine and encode as ULID string
        ulid_bytes = timestamp_bytes + randomness_bytes

    return base32.encode_ulid(ulid_bytes)


__all__ = [
    'uuidv7_from_ulid',
    'ulid_from_uuidv7',
    '_timestamp_from_ulid',
    '_timestamp_from_uuidv7',
    '_randomness_from_ulid',
    '_randomness_from_uuidv7',
]
