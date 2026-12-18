from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class CheckoutSession:
    external_reference: str
    verification_token: str
    is_test_mode: bool


class BasePaymentProvider(ABC):
    """Payment abstraction layer allowing future integration with Payme, Click, Uzum, etc."""

    provider_name: str = "base"

    @abstractmethod
    def create_checkout(self, user_id: int, plan_code: str, amount_uzs: int) -> CheckoutSession:
        raise NotImplementedError

    @abstractmethod
    def verify_confirmation(self, payment, submitted_token: str) -> bool:
        raise NotImplementedError
