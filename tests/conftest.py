import pytest

from tests.fake_country import FakeCountry


@pytest.fixture
def country():
    return FakeCountry()
