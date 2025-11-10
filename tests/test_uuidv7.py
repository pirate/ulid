"""
Tests for UUIDv7 conversion functionality.
"""
import datetime
import pytest

from ulid import uuidv7
from ulid import new as new_ulid


class TestTimestampExtraction:
    """Test timestamp extraction from ULID and UUIDv7."""

    def test_timestamp_from_ulid_simple(self):
        """Test extracting timestamp from a known ULID."""
        # ULID for 2017-06-16T05:02:02.893Z
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        ts = uuidv7._timestamp_from_ulid(ulid_str)

        assert isinstance(ts, datetime.datetime)
        assert ts.year == 2017
        assert ts.month == 6
        assert ts.day == 16
        assert ts.hour == 5
        assert ts.minute == 2
        assert ts.second == 2
        # Millisecond precision
        assert 890 <= ts.microsecond // 1000 <= 895

    def test_timestamp_from_ulid_epoch(self):
        """Test extracting timestamp from ULID at epoch."""
        # Minimum ULID (epoch time)
        ulid_str = '00000000000000000000000000'
        ts = uuidv7._timestamp_from_ulid(ulid_str)

        assert ts.year == 1970
        assert ts.month == 1
        assert ts.day == 1

    def test_timestamp_from_ulid_invalid(self):
        """Test error handling for invalid ULID strings."""
        with pytest.raises(ValueError):
            uuidv7._timestamp_from_ulid('INVALID')

        with pytest.raises(ValueError):
            uuidv7._timestamp_from_ulid(123)

    def test_timestamp_from_uuidv7_simple(self):
        """Test extracting timestamp from UUIDv7."""
        # Create a UUIDv7 from a known ULID
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ts = uuidv7._timestamp_from_uuidv7(uuid_str)

        assert isinstance(ts, datetime.datetime)
        assert ts.year == 2017
        assert ts.month == 6
        assert ts.day == 16

    def test_timestamp_from_uuidv7_invalid(self):
        """Test error handling for invalid UUIDv7 strings."""
        with pytest.raises(ValueError):
            uuidv7._timestamp_from_uuidv7('INVALID')

        # Wrong version
        with pytest.raises(ValueError):
            uuidv7._timestamp_from_uuidv7('00000000-0000-4000-8000-000000000000')


class TestRandomnessExtraction:
    """Test randomness extraction from ULID and UUIDv7."""

    def test_randomness_from_ulid(self):
        """Test extracting randomness from ULID."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        randomness = uuidv7._randomness_from_ulid(ulid_str)

        assert isinstance(randomness, bytes)
        assert len(randomness) == 10  # 80 bits = 10 bytes

    def test_randomness_from_ulid_all_zeros(self):
        """Test extracting randomness from ULID with zero randomness."""
        ulid_str = '01BJQM7SC70000000000000000'
        randomness = uuidv7._randomness_from_ulid(ulid_str)

        assert randomness == b'\x00' * 10

    def test_randomness_from_ulid_invalid(self):
        """Test error handling for invalid ULID strings."""
        with pytest.raises(ValueError):
            uuidv7._randomness_from_ulid('INVALID')

    def test_randomness_from_uuidv7(self):
        """Test extracting randomness from UUIDv7."""
        # Create UUIDv7 from ULID
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        randomness = uuidv7._randomness_from_uuidv7(uuid_str)

        assert isinstance(randomness, bytes)
        assert len(randomness) == 10  # 80 bits = 10 bytes

    def test_randomness_from_uuidv7_invalid(self):
        """Test error handling for invalid UUIDv7 strings."""
        with pytest.raises(ValueError):
            uuidv7._randomness_from_uuidv7('INVALID')


class TestULIDToUUIDv7Conversion:
    """Test ULID to UUIDv7 conversion."""

    def test_ulid_to_uuidv7_simple(self):
        """Test basic ULID to UUIDv7 conversion."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        # Verify format
        assert isinstance(uuid_str, str)
        assert len(uuid_str) == 36  # Standard UUID format with hyphens
        assert uuid_str.count('-') == 4

        # Verify version (13th character should be '7')
        assert uuid_str[14] == '7'

        # Verify variant (17th character should be 8, 9, a, or b)
        assert uuid_str[19] in '89ab'

    def test_ulid_to_uuidv7_epoch(self):
        """Test conversion of ULID at epoch."""
        ulid_str = '00000000000000000000000000'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        assert uuid_str[14] == '7'  # Version 7
        assert uuid_str[19] in '89ab'  # Variant

    def test_ulid_to_uuidv7_max_timestamp(self):
        """Test conversion of ULID with large timestamp."""
        # Large timestamp (still within 48-bit range)
        ulid_str = '7ZZZZZZZZZ0000000000000000'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        assert uuid_str[14] == '7'

    def test_ulid_to_uuidv7_invalid(self):
        """Test error handling for invalid inputs."""
        with pytest.raises(ValueError):
            uuidv7.uuidv7_from_ulid('INVALID')

        with pytest.raises(ValueError):
            uuidv7.uuidv7_from_ulid(123)

    def test_ulid_to_uuidv7_with_random_ulids(self):
        """Test conversion with newly generated ULIDs."""
        for _ in range(10):
            ulid_obj = new_ulid()
            ulid_str = str(ulid_obj)
            uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

            # Verify it's a valid UUIDv7
            assert len(uuid_str) == 36
            assert uuid_str[14] == '7'
            assert uuid_str[19] in '89ab'


class TestUUIDv7ToULIDConversion:
    """Test UUIDv7 to ULID conversion."""

    def test_uuidv7_to_ulid_simple(self):
        """Test basic UUIDv7 to ULID conversion."""
        # Start with a ULID, convert to UUIDv7, then back
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Verify format
        assert isinstance(ulid_result, str)
        assert len(ulid_result) == 26

    def test_uuidv7_to_ulid_invalid(self):
        """Test error handling for invalid inputs."""
        with pytest.raises(ValueError):
            uuidv7.ulid_from_uuidv7('INVALID')

        # Wrong version
        with pytest.raises(ValueError):
            uuidv7.ulid_from_uuidv7('00000000-0000-4000-8000-000000000000')

        # Wrong variant
        with pytest.raises(ValueError):
            uuidv7.ulid_from_uuidv7('00000000-0000-7000-0000-000000000000')


class TestRoundtripConversion:
    """Test roundtrip conversions (ULID -> UUIDv7 -> ULID)."""

    def test_roundtrip_timestamp_preserved(self):
        """Test that timestamp is fully preserved in roundtrip."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Extract original timestamp
        ts_original = uuidv7._timestamp_from_ulid(ulid_str)

        # Convert to UUIDv7 and back
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Extract resulting timestamp
        ts_result = uuidv7._timestamp_from_ulid(ulid_result)

        # Timestamps should match exactly
        assert ts_original == ts_result

    def test_roundtrip_randomness_partial_loss(self):
        """Test that randomness has expected loss in roundtrip."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Extract original randomness
        rand_original = uuidv7._randomness_from_ulid(ulid_str)

        # Convert to UUIDv7 and back
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Extract resulting randomness
        rand_result = uuidv7._randomness_from_ulid(ulid_result)

        # Due to 6-bit loss, the upper 6 bits should be zeroed
        # Convert to integers for comparison
        rand_orig_int = int.from_bytes(rand_original, byteorder='big')
        rand_result_int = int.from_bytes(rand_result, byteorder='big')

        # Mask off the upper 6 bits from original
        mask_74_bits = (1 << 74) - 1
        rand_orig_masked = rand_orig_int & mask_74_bits

        # Result should match the masked original
        assert rand_result_int == rand_orig_masked

    def test_roundtrip_ulid_timestamp_portion_exact(self):
        """Test that timestamp portion of ULID string matches in roundtrip."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Convert to UUIDv7 and back
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Timestamp portion (first 10 characters) should match exactly
        assert ulid_str[:10] == ulid_result[:10]

    def test_roundtrip_multiple_random_ulids(self):
        """Test roundtrip with multiple randomly generated ULIDs."""
        for _ in range(10):
            ulid_obj = new_ulid()
            ulid_str = str(ulid_obj)

            # Roundtrip
            uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
            ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

            # Timestamp should be exact
            assert ulid_str[:10] == ulid_result[:10]

    def test_roundtrip_uuidv7_to_uuidv7(self):
        """Test that UUIDv7 -> ULID -> UUIDv7 preserves the UUID."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        # Roundtrip back
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)
        uuid_result = uuidv7.uuidv7_from_ulid(ulid_result)

        # UUIDs should match (since randomness loss happens on first conversion)
        assert uuid_str == uuid_result


class TestTimestampConsistency:
    """Test that timestamps remain consistent across conversions."""

    def test_timestamp_consistency_extraction(self):
        """Test that timestamp extraction is consistent between ULID and UUIDv7."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        ts_ulid = uuidv7._timestamp_from_ulid(ulid_str)
        ts_uuid = uuidv7._timestamp_from_uuidv7(uuid_str)

        # Both should represent the same time
        assert ts_ulid == ts_uuid

    def test_timestamp_consistency_current_time(self):
        """Test timestamp consistency with current time."""
        ulid_obj = new_ulid()
        ulid_str = str(ulid_obj)
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        ts_ulid = uuidv7._timestamp_from_ulid(ulid_str)
        ts_uuid = uuidv7._timestamp_from_uuidv7(uuid_str)

        # Should be very close to now
        now = datetime.datetime.now(datetime.timezone.utc)
        delta_ulid = abs((now - ts_ulid).total_seconds())
        delta_uuid = abs((now - ts_uuid).total_seconds())

        assert delta_ulid < 1.0  # Within 1 second
        assert delta_uuid < 1.0
        assert ts_ulid == ts_uuid


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_all_zeros_ulid(self):
        """Test conversion of all-zeros ULID."""
        ulid_str = '00000000000000000000000000'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Should roundtrip perfectly (no randomness to lose)
        assert ulid_str == ulid_result

    def test_max_randomness_ulid(self):
        """Test conversion of ULID with maximum randomness."""
        # Maximum randomness value
        ulid_str = '01BJQM7SC7ZZZZZZZZZZZZZZZZ'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str)

        # Timestamp should match
        assert ulid_str[:10] == ulid_result[:10]

    def test_uuid_format_variations(self):
        """Test that various UUID format variations are handled."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

        # Test with hyphens (standard)
        ulid_result1 = uuidv7.ulid_from_uuidv7(uuid_str)

        # Test without hyphens
        uuid_no_hyphens = uuid_str.replace('-', '')
        ulid_result2 = uuidv7.ulid_from_uuidv7(uuid_no_hyphens)

        # Test with braces
        uuid_with_braces = '{' + uuid_str + '}'
        ulid_result3 = uuidv7.ulid_from_uuidv7(uuid_with_braces)

        # All should produce the same result
        assert ulid_result1 == ulid_result2 == ulid_result3

    def test_lowercase_uuid_accepted(self):
        """Test that lowercase UUIDs are accepted."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)
        uuid_lower = uuid_str.lower()

        # Should work with lowercase
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_lower)
        assert ulid_result == uuidv7.ulid_from_uuidv7(uuid_str)


class TestDataIntegrity:
    """Test data integrity and properties."""

    def test_version_field_always_7(self):
        """Test that version field is always 7 in generated UUIDs."""
        for _ in range(10):
            ulid_obj = new_ulid()
            uuid_str = uuidv7.uuidv7_from_ulid(str(ulid_obj))
            assert uuid_str[14] == '7'

    def test_variant_field_always_valid(self):
        """Test that variant field is always valid RFC 4122."""
        for _ in range(10):
            ulid_obj = new_ulid()
            uuid_str = uuidv7.uuidv7_from_ulid(str(ulid_obj))
            # Variant bits should be 10xx in binary, which is 8-b in hex
            assert uuid_str[19] in '89ab'

    def test_uniqueness_preserved(self):
        """Test that different ULIDs produce different UUIDs."""
        ulid1 = str(new_ulid())
        ulid2 = str(new_ulid())

        uuid1 = uuidv7.uuidv7_from_ulid(ulid1)
        uuid2 = uuidv7.uuidv7_from_ulid(ulid2)

        assert uuid1 != uuid2

    def test_sortability_preserved(self):
        """Test that lexicographic sorting is preserved."""
        import time

        ulids = []
        uuids = []

        for _ in range(5):
            ulid_obj = new_ulid()
            ulid_str = str(ulid_obj)
            uuid_str = uuidv7.uuidv7_from_ulid(ulid_str)

            ulids.append(ulid_str)
            uuids.append(uuid_str)

            time.sleep(0.01)  # Small delay to ensure different timestamps

        # Both should be sorted (assuming monotonic time)
        assert ulids == sorted(ulids)
        assert uuids == sorted(uuids)


class TestRawMode:
    """Test raw mode for perfect roundtrip conversion."""

    def test_raw_mode_perfect_roundtrip(self):
        """Test that raw mode provides perfect roundtrip with zero data loss."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Convert to UUID with raw=True
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)

        # Convert back with raw=True
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=True)

        # Should be identical
        assert ulid_str == ulid_result

    def test_raw_mode_all_bits_preserved(self):
        """Test that all 128 bits are preserved in raw mode."""
        from ulid import base32

        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Get original bytes
        ulid_bytes = base32.decode_ulid(ulid_str)

        # Convert via raw mode
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)
        uuid_bytes = bytes.fromhex(uuid_str.replace('-', ''))

        # Bytes should match exactly
        assert ulid_bytes == uuid_bytes

    def test_raw_mode_no_version_validation(self):
        """Test that raw mode doesn't validate version/variant bits."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # In raw mode, the resulting UUID won't necessarily have version=7
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)

        # The version field location might not be '7'
        # (it will contain whatever bits were in that position of the ULID)
        # This is expected behavior - raw mode bypasses validation

        # But we can still convert back without error
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=True)
        assert ulid_result == ulid_str

    def test_raw_mode_multiple_ulids(self):
        """Test raw mode with multiple randomly generated ULIDs."""
        for _ in range(10):
            ulid_obj = new_ulid()
            ulid_str = str(ulid_obj)

            # Raw roundtrip
            uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)
            ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=True)

            # Perfect match
            assert ulid_str == ulid_result

    def test_raw_mode_preserves_randomness(self):
        """Test that raw mode preserves all randomness bits."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Extract original randomness
        rand_original = uuidv7._randomness_from_ulid(ulid_str)

        # Roundtrip via raw mode
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=True)

        # Extract resulting randomness
        rand_result = uuidv7._randomness_from_ulid(ulid_result)

        # Should match exactly
        assert rand_original == rand_result

    def test_compliant_mode_loses_6_bits(self):
        """Test that compliant mode loses exactly 6 bits of randomness."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Extract original randomness
        rand_original = uuidv7._randomness_from_ulid(ulid_str)
        rand_orig_int = int.from_bytes(rand_original, byteorder='big')

        # Roundtrip via compliant mode
        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=False)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=False)

        # Extract resulting randomness
        rand_result = uuidv7._randomness_from_ulid(ulid_result)
        rand_result_int = int.from_bytes(rand_result, byteorder='big')

        # Mask off upper 6 bits from original
        mask_74_bits = (1 << 74) - 1
        rand_orig_masked = rand_orig_int & mask_74_bits

        # Result should match the masked original
        assert rand_result_int == rand_orig_masked

        # But not match the full original (unless upper 6 bits were 0)
        if rand_orig_int >> 74 != 0:
            assert rand_result_int != rand_orig_int

    def test_raw_vs_compliant_comparison(self):
        """Compare raw and compliant mode results."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Raw mode
        uuid_raw = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)
        ulid_raw = uuidv7.ulid_from_uuidv7(uuid_raw, raw=True)

        # Compliant mode
        uuid_compliant = uuidv7.uuidv7_from_ulid(ulid_str, raw=False)
        ulid_compliant = uuidv7.ulid_from_uuidv7(uuid_compliant, raw=False)

        # Raw should match original exactly
        assert ulid_str == ulid_raw

        # Compliant should match timestamp only
        assert ulid_str[:10] == ulid_compliant[:10]

        # UUIDs should be different
        assert uuid_raw != uuid_compliant

    def test_raw_mode_zero_ulid(self):
        """Test raw mode with all-zeros ULID."""
        ulid_str = '00000000000000000000000000'

        uuid_str = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)
        ulid_result = uuidv7.ulid_from_uuidv7(uuid_str, raw=True)

        assert ulid_str == ulid_result
        # UUID should also be all zeros
        assert uuid_str == '00000000-0000-0000-0000-000000000000'

    def test_mixing_raw_and_compliant_modes_error(self):
        """Test that mixing raw and compliant modes gives expected behavior."""
        ulid_str = '01BJQM7SC7D5VVTG3J68ABFQ3N'

        # Create UUID in compliant mode
        uuid_compliant = uuidv7.uuidv7_from_ulid(ulid_str, raw=False)

        # Try to decode in raw mode - will work but give wrong result
        ulid_wrong = uuidv7.ulid_from_uuidv7(uuid_compliant, raw=True)

        # Won't match original because version/variant bits are interpreted as data
        assert ulid_wrong != ulid_str

        # Create UUID in raw mode
        uuid_raw = uuidv7.uuidv7_from_ulid(ulid_str, raw=True)

        # Try to decode in compliant mode - will fail validation
        # (unless the ULID happens to have version=7 bits in the right place)
        try:
            ulid_wrong2 = uuidv7.ulid_from_uuidv7(uuid_raw, raw=False)
            # If it doesn't raise, timestamp portion should still work
            assert ulid_str[:10] == ulid_wrong2[:10]
        except ValueError:
            # Expected if version/variant bits aren't correct
            pass
