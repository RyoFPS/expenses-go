import json
from pathlib import Path

import pytest

from app.parsers import AmountMissing, ParseError, get_parser
from app.parsers.btn import BtnParser

SAMPLES = json.loads(
    (Path(__file__).parent / "fixtures" / "btn" / "notifications.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    ("key", "name"),
    [
        ("payment_gen_motor", "GEN MOTOR"),
        ("payment_soto", "SOTO MIE BOGOR 99 BNK OJI"),
        ("transfer_truncated", "BUDI CONTOH"),
        ("transfer_bank", "ALEK CONTOH"),
    ],
)
def test_btn_transaction_titles_need_amount(key, name) -> None:
    s = SAMPLES[key]
    assert get_parser(s["package_name"]).parse(s["title"], s["text"]) == AmountMissing(merchant=name)


def test_btn_unknown_successful_title_fails() -> None:
    with pytest.raises(ParseError):
        BtnParser().parse("Top Up Something Successful", "")


@pytest.mark.parametrize(
    "title",
    [
        "Jaga keamanan rekening dimulai dari kebiasaan  ...",
        "Payment GEN MOTOR Failed",
        "Pindah KPR-nya, ringankan cicilannya!",
    ],
)
def test_btn_other_titles_ignored(title) -> None:
    assert BtnParser().parse(title, "promo") is None
