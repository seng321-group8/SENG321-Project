import unittest

from career_advising.domain import tokens as T

SECRET = "test-secret"
NOW = 1_800_000_000


class TokenTests(unittest.TestCase):
    def test_access_token_roundtrip(self):
        token = T.make_access_token("u-1", "STUDENT", SECRET, 3600, now=NOW)
        claims = T.decode(token, SECRET, T.ACCESS, now=NOW + 10)
        self.assertEqual((claims["sub"], claims["role"]), ("u-1", "STUDENT"))

    def test_expired_token_rejected(self):
        token = T.make_access_token("u-1", "STUDENT", SECRET, 60, now=NOW)
        with self.assertRaises(T.TokenError):
            T.decode(token, SECRET, T.ACCESS, now=NOW + 60)       # exactly at expiry
        T.decode(token, SECRET, T.ACCESS, now=NOW + 59)

    def test_wrong_secret_and_tampering_rejected(self):
        token = T.make_access_token("u-1", "STUDENT", SECRET, 3600, now=NOW)
        with self.assertRaises(T.TokenError):
            T.decode(token, "other-secret", T.ACCESS, now=NOW)
        head, body, sig = token.split(".")
        forged = T.encode({"sub": "u-1", "role": "ADMIN", "typ": "access", "exp": NOW + 3600}, "other-secret")
        with self.assertRaises(T.TokenError):
            T.decode(forged, SECRET, T.ACCESS, now=NOW)
        with self.assertRaises(T.TokenError):
            T.decode(f"{head}.{body}.{sig[:-2]}xx", SECRET, T.ACCESS, now=NOW)

    def test_token_types_are_not_interchangeable(self):
        verify = T.make_verification_token("u-1", SECRET, 3600, now=NOW)
        with self.assertRaises(T.TokenError):
            T.decode(verify, SECRET, T.ACCESS, now=NOW)
        access = T.make_access_token("u-1", "STUDENT", SECRET, 3600, now=NOW)
        with self.assertRaises(T.TokenError):
            T.decode(access, SECRET, T.VERIFY, now=NOW)

    def test_malformed_and_none_algorithm_rejected(self):
        for bad in (None, "", "abc", "a.b", "a.b.c.d", 123):
            with self.assertRaises(T.TokenError, msg=repr(bad)):
                T.decode(bad, SECRET, T.ACCESS, now=NOW)
        none_alg = T._b64(b'{"alg":"none","typ":"JWT"}') + "." + T._b64(b'{"sub":"u-1","typ":"access","exp":9999999999}') + "."
        with self.assertRaises(T.TokenError):
            T.decode(none_alg, SECRET, T.ACCESS, now=NOW)

    def test_missing_subject_rejected(self):
        token = T.encode({"typ": "access", "exp": NOW + 100}, SECRET)
        with self.assertRaises(T.TokenError):
            T.decode(token, SECRET, T.ACCESS, now=NOW)
