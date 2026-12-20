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
        ("purchase_gopay", "GoPay"),
        ("purchase_dana", "Dana"),
    ],
)
def test_btn_transaction_titles_need_amount(key, name) -> None:
    s = SAMPLES[key]
    assert get_parser(s["package_name"]).parse(s["title"], s["text"]) == AmountMissing(merchant=name)


@pytest.mark.parametrize("title", ["Top Up Something Successful", "Top Up Something Berhasil"])
def test_btn_unknown_successful_title_fails(title) -> None:
    with pytest.raises(ParseError):
        BtnParser().parse(title, "")


def test_gopay_topup_from_bank_app_is_income() -> None:
    s = SAMPLES["gopay_topup_from_btn"]
    result = get_parser(s["package_name"]).parse(s["title"], s["text"])
    assert (result.type, result.amount, result.merchant) == ("income", 300_000, None)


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


def test_dana_topup_from_bank_app_is_income() -> None:
    s = SAMPLES["dana_topup_from_btn"]
    result = get_parser(s["package_name"]).parse(s["title"], s["text"])
    assert (result.type, result.amount, result.merchant) == ("income", 360_000, None)


def test_dana_other_notice_ignored() -> None:
    assert get_parser("id.dana").parse("DANA", "Ada promo cashback buat kamu. Cek sekarang!") is None
