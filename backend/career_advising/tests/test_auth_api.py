"""API tests for registration, e-mail verification, login and role checks (#87).
They need the Django project (pytest-django / manage.py test) and run in CI."""
import re
import unittest

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from career_advising.accounts.authentication import token_secret
from career_advising.accounts.permissions import IsAdmin, roles_required
from career_advising.domain import tokens

User = get_user_model()
BASE = "/api/v1/auth/"
EMAIL = "s230205030@ankarabilim.edu.tr"
PASSWORD = "correct-horse"


def register(client, email=EMAIL, password=PASSWORD, full_name="Ali Veli"):
    return client.post(BASE + "register", {"email": email, "password": password, "fullName": full_name}, format="json")


class _AdminOnly(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        return Response({"ok": True})


class _AdvisorOrAdmin(APIView):
    permission_classes = [IsAuthenticated, roles_required("ADVISOR", "ADMIN")]

    def get(self, request):
        return Response({"ok": True})


class AuthApiCase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def verification_token(self):
        body = mail.outbox[-1].body
        return re.search(r"token=([\w\-.]+)", body).group(1)

    def register_and_verify(self, email=EMAIL):
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(register(self.client, email=email).status_code, 201)
        res = self.client.post(BASE + "verify-email", {"token": self.verification_token()}, format="json")
        self.assertEqual(res.status_code, 200)


class RegisterTests(AuthApiCase):
    def test_register_creates_unverified_student_and_sends_link(self):
        with self.captureOnCommitCallbacks(execute=True):
            res = register(self.client, email="  S230205030@ANKARABILIM.edu.tr ")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json(), {"email": EMAIL, "verificationRequired": True})
        user = User.objects.get(email=EMAIL)
        self.assertEqual((user.role, user.email_verified, user.student_no), ("STUDENT", False, "230205030"))
        self.assertNotEqual(user.password, PASSWORD)           # stored hashed
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [EMAIL])
        self.assertIn("/verify-email?token=", mail.outbox[0].body)

    def test_email_rules_return_specific_codes(self):
        cases = [("s230205030@gmail.com", "EMAIL_DOMAIN_NOT_ALLOWED"),
                 ("s23020503@ankarabilim.edu.tr", "STUDENT_EMAIL_FORMAT_INVALID"),       # 8 digits
                 ("s2302050301@ankarabilim.edu.tr", "STUDENT_EMAIL_FORMAT_INVALID"),     # 10 digits
                 ("ayse.yilmaz@ankarabilim.edu.tr", "ADVISOR_SELF_REGISTRATION_NOT_ALLOWED")]
        for email, code in cases:
            res = register(self.client, email=email)
            self.assertEqual(res.status_code, 400, email)
            self.assertEqual(res.json()["code"], code, email)
        self.assertEqual(User.objects.count(), 0)

    def test_short_password_is_rejected_with_field_detail(self):
        res = register(self.client, password="1234567")
        self.assertEqual(res.status_code, 400)
        body = res.json()
        self.assertEqual(body["code"], "VALIDATION_ERROR")
        self.assertEqual(body["details"][0]["field"], "password")
        self.assertEqual(register(self.client, password="12345678").status_code, 201)       # 8 is accepted

    def test_missing_fields_are_validation_errors(self):
        res = self.client.post(BASE + "register", {"email": EMAIL}, format="json")
        self.assertEqual(res.status_code, 400)
        fields = {d["field"] for d in res.json()["details"]}
        self.assertEqual(fields, {"password", "fullName"})

    def test_duplicate_email_is_409_even_with_different_case(self):
        self.assertEqual(register(self.client).status_code, 201)
        res = register(self.client, email=EMAIL.upper())
        self.assertEqual((res.status_code, res.json()["code"]), (409, "EMAIL_ALREADY_REGISTERED"))
        self.assertEqual(User.objects.count(), 1)


class VerifyAndLoginTests(AuthApiCase):
    def test_unverified_account_cannot_log_in(self):
        register(self.client)
        res = self.client.post(BASE + "login", {"email": EMAIL, "password": PASSWORD}, format="json")
        self.assertEqual((res.status_code, res.json()["code"]), (403, "EMAIL_NOT_VERIFIED"))

    def test_verify_then_login_returns_token_and_user(self):
        self.register_and_verify()
        res = self.client.post(BASE + "login", {"email": EMAIL.upper(), "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        user = User.objects.get(email=EMAIL)
        self.assertEqual(body["user"], {"id": str(user.id), "email": EMAIL, "fullName": "Ali Veli", "role": "STUDENT"})
        claims = tokens.decode(body["token"], token_secret(), tokens.ACCESS)
        self.assertEqual((claims["sub"], claims["role"]), (str(user.id), "STUDENT"))

    def test_used_link_cannot_be_used_again(self):
        self.register_and_verify()
        res = self.client.post(BASE + "verify-email", {"token": self.verification_token()}, format="json")
        self.assertEqual((res.status_code, res.json()["code"]), (409, "EMAIL_ALREADY_VERIFIED"))

    def test_invalid_expired_and_wrong_type_tokens_never_activate(self):
        register(self.client)
        user = User.objects.get(email=EMAIL)
        expired = tokens.make_verification_token(user.id, token_secret(), -10)
        access = tokens.make_access_token(user.id, "STUDENT", token_secret(), 3600)
        for bad in ("garbage", expired, access, tokens.make_verification_token(user.id, "other-secret", 3600)):
            res = self.client.post(BASE + "verify-email", {"token": bad}, format="json")
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VERIFICATION_TOKEN_INVALID"), bad)
        user.refresh_from_db()
        self.assertFalse(user.email_verified)

    def test_wrong_password_and_unknown_user_look_the_same(self):
        self.register_and_verify()
        wrong = self.client.post(BASE + "login", {"email": EMAIL, "password": "nope-nope"}, format="json")
        unknown = self.client.post(BASE + "login", {"email": "s111111111@ankarabilim.edu.tr", "password": "x"}, format="json")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())


class ResendTests(AuthApiCase):
    def test_same_answer_for_known_and_unknown_addresses(self):
        register(self.client)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            known = self.client.post(BASE + "resend-verification", {"email": EMAIL}, format="json")
            unknown = self.client.post(BASE + "resend-verification", {"email": "s111111111@ankarabilim.edu.tr"}, format="json")
        self.assertEqual((known.status_code, unknown.status_code), (202, 202))
        self.assertEqual(known.content, unknown.content)
        self.assertEqual(len(mail.outbox), 1)                   # only the real, unverified account got a mail

    @override_settings(RESEND_VERIFICATION_LIMIT=2)
    def test_rate_limit_returns_429_after_threshold(self):
        codes = [self.client.post(BASE + "resend-verification", {"email": EMAIL}, format="json").status_code
                 for _ in range(3)]
        self.assertEqual(codes, [202, 202, 429])

    def test_invalid_email_is_400(self):
        res = self.client.post(BASE + "resend-verification", {"email": "not-an-email"}, format="json")
        self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"))


class _AnyUser(APIView):
    """Stands in for any protected operation: default authentication and permission classes."""

    def get(self, request):
        return Response({"id": str(request.user.id)})


class BearerAndRoleTests(AuthApiCase):
    def call(self, authorization=None):
        extra = {"HTTP_AUTHORIZATION": authorization} if authorization is not None else {}
        return _AnyUser.as_view()(APIRequestFactory().get("/x", **extra))

    def login_token(self):
        self.register_and_verify()
        return self.client.post(BASE + "login", {"email": EMAIL, "password": PASSWORD}, format="json").json()["token"]

    def test_protected_endpoint_needs_a_valid_token(self):
        self.assertEqual(self.call().status_code, 401)
        res = self.call("Bearer not.a.token")
        self.assertEqual((res.status_code, res.data["code"]), (401, "UNAUTHORIZED"))
        self.assertEqual(self.call("Bearer").status_code, 401)
        user = User.objects.create_user(username="x@ankarabilim.edu.tr", email="x@ankarabilim.edu.tr", password="x")
        expired = tokens.make_access_token(user.id, "STUDENT", token_secret(), -5)
        self.assertEqual(self.call(f"Bearer {expired}").status_code, 401)

    def test_valid_token_is_accepted(self):
        token = self.login_token()
        res = self.call(f"Bearer {token}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["id"], str(User.objects.get(email=EMAIL).id))

    def test_role_check_gives_403_for_wrong_role_and_401_without_login(self):
        factory = APIRequestFactory()
        student = User.objects.create_user(username="s1@ankarabilim.edu.tr", email="s1@ankarabilim.edu.tr",
                                           password="x", role="STUDENT", email_verified=True)
        admin = User.objects.create_user(username="a1@ankarabilim.edu.tr", email="a1@ankarabilim.edu.tr",
                                         password="x", role="ADMIN", email_verified=True)
        advisor = User.objects.create_user(username="b.c@ankarabilim.edu.tr", email="b.c@ankarabilim.edu.tr",
                                           password="x", role="ADVISOR", email_verified=True)

        def call(view, user):
            request = factory.get("/x")
            if user is not None:
                force_authenticate(request, user=user)
            return view.as_view()(request)

        res = call(_AdminOnly, student)
        self.assertEqual((res.status_code, res.data["code"]), (403, "FORBIDDEN"))
        self.assertEqual(call(_AdminOnly, advisor).status_code, 403)
        self.assertEqual(call(_AdminOnly, admin).status_code, 200)
        self.assertEqual(call(_AdminOnly, None).status_code, 401)
        self.assertEqual(call(_AdvisorOrAdmin, advisor).status_code, 200)
        self.assertEqual(call(_AdvisorOrAdmin, student).status_code, 403)
