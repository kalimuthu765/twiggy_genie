from app.auth import create_access_token, decode_token, hash_password, verify_password


def test_password_hash_and_verify_roundtrip():
    # Regression test: passlib[bcrypt]==1.7.4 + bcrypt>=4.1 silently breaks
    # hash_password with "password cannot be longer than 72 bytes" even for
    # short passwords, because passlib's own internal self-test hash fails
    # first. Pin bcrypt==4.0.1 (see requirements.txt) and this has to pass.
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert verify_password("correct horse battery staple", hashed) is True
    assert verify_password("wrong password", hashed) is False


def test_access_token_roundtrip():
    token = create_access_token("user-123")
    assert decode_token(token) == "user-123"
