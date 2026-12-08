from app.core.security import hash_password, verify_password


def test_password_hash_round_trip() -> None:
    encoded = hash_password("correct horse")
    assert verify_password("correct horse", encoded)
    assert not verify_password("wrong horse", encoded)


def test_malformed_password_hash_is_rejected() -> None:
    assert not verify_password("anything", "not-a-valid-hash")
