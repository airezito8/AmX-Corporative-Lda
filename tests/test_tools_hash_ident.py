from tools_hash_ident import compute_hashes, identify_hash


def test_compute_and_identify_hashes():
    digests = compute_hashes("AmX")
    assert len(digests["md5"]) == 32
    assert len(digests["sha1"]) == 40
    assert len(digests["sha256"]) == 64
    assert len(digests["sha512"]) == 128

    assert "MD5" in identify_hash(digests["md5"])
    assert "SHA-1" in identify_hash(digests["sha1"])
    assert "SHA-256" in identify_hash(digests["sha256"])
    assert "SHA-512" in identify_hash(digests["sha512"])


def test_identify_bcrypt_and_empty():
    bcrypt_sample = "$2b$12$" + "a" * 53
    assert identify_hash(bcrypt_sample) == ["bcrypt"]
    assert identify_hash("") == []
