import hashlib
import hmac
import secrets

from django.conf import settings

from .base import BasePaymentProvider, CheckoutSession


class TestPaymentProvider(BasePaymentProvider):
    """
    Safe Test Mode payment provider.
    - Never collects card numbers, CVV, PIN, or bank passwords.
    - Generates an HMAC-signed verification token that must be explicitly verified
      before a payment can transition from pending -> succeeded.
    """

    provider_name = "test"

    def _hash_token(self, external_reference: str, token: str) -> str:
        secret = (settings.ISHONCH_PAYMENT_SECRET or settings.SECRET_KEY).encode("utf-8")
        msg = f"{external_reference}:{token}".encode("utf-8")
        return hmac.new(secret, msg, hashlib.sha256).hexdigest()

    def create_checkout(self, user_id: int, plan_code: str, amount_uzs: int) -> CheckoutSession:
        ref = f"TEST-{user_id}-{plan_code.upper()}-{secrets.token_hex(6).upper()}"
        token = secrets.token_urlsafe(24)
        return CheckoutSession(
            external_reference=ref,
            verification_token=token,
            is_test_mode=True,
        )

    def hash_for_storage(self, external_reference: str, token: str) -> str:
        return self._hash_token(external_reference, token)

    def verify_confirmation(self, payment, submitted_token: str) -> bool:
        if not submitted_token or not payment.verification_token_hash:
            return False
        expected = self._hash_token(payment.external_reference, submitted_token)
        return hmac.compare_digest(expected, payment.verification_token_hash)
