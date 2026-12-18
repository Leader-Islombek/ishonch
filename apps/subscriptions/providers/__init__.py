from django.conf import settings

from .test_provider import TestPaymentProvider


def get_payment_provider():
    name = getattr(settings, "ISHONCH_PAYMENT_PROVIDER", "test")
    if name == "test":
        return TestPaymentProvider()
    return TestPaymentProvider()
