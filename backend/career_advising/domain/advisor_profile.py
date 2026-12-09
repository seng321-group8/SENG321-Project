"""Advisor profile validation (pure Python). Changing a profile never touches existing student assignments:
the profile is only read by future matching runs."""
from dataclasses import dataclass
from typing import FrozenSet, Iterable, Tuple

from .errors import InvalidAdvisorProfile

MIN_INTERESTS, MAX_INTERESTS = 1, 15
VALID_YEARS = frozenset({1, 2, 3, 4})
BIO_MAX_LENGTH = 1000                    # assumption: confirm with the product owner


@dataclass(frozen=True)
class AdvisorProfileData:
    bio: str
    interest_ids: FrozenSet[int]
    served_years: Tuple[int, ...]
    offers_online: bool


def validate_profile(bio, interest_ids: Iterable[int], served_years: Iterable[int], offers_online) -> AdvisorProfileData:
    if not isinstance(offers_online, bool):
        raise InvalidAdvisorProfile("Online tercihi true veya false olmalıdır.")
    bio = (bio or "").strip()
    if len(bio) > BIO_MAX_LENGTH:
        raise InvalidAdvisorProfile(f"Tanıtım yazısı en fazla {BIO_MAX_LENGTH} karakter olabilir.")
    interests = frozenset(interest_ids)
    if not (MIN_INTERESTS <= len(interests) <= MAX_INTERESTS):
        raise InvalidAdvisorProfile(f"{MIN_INTERESTS} ile {MAX_INTERESTS} arasında ilgi alanı seçmelisiniz.")
    years = frozenset(served_years)
    if not years or not years <= VALID_YEARS:
        raise InvalidAdvisorProfile("Hizmet verilen sınıflar 1-4 arasında olmalı ve boş olmamalıdır.")
    return AdvisorProfileData(bio=bio, interest_ids=interests, served_years=tuple(sorted(years)), offers_online=offers_online)
