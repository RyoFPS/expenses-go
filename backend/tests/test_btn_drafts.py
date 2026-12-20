"""D-046: draf BTN tanpa nominal (needs_amount) dan pemasangan nama ke uang masuk."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Account, RawNotification, Transaction
from app.models.enums import AccountType, ParseStatus, TransactionType
from app.services.draft_matcher import names_match
from app.services.processing import reparse

T0 = datetime(2026, 12, 20, 5, 0, tzinfo=UTC)
BTN, JAGO, DANA, BCA = (
    "id.co.btn.mobilebanking.android",
    "com.jago.digitalBanking",
    "id.dana",
    "com.bca.mybca.omni.android",
)
JAGO_IN = "BUDI CONTOH has sent Rp3.000.000 to you. Need help? Contact Tanya Jago at 1500 746."


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("Ryo Games", "Ryo Games, Service", True),
        ("RAMADHONI GIBRAN MAULANA", "ramadhoni gibran maulana", True),
        ("ryo", "ryogames", False),
        ("", "x", False),
        (None, "x", False),
    ],
)
def test_names_match(a, b, expected) -> None:
    assert names_match(a, b) is expected


@pytest.fixture
async def accounts(db_sessionmaker) -> dict[str, Account]:
    async with db_sessionmaker() as s:
        accs = {
            "BTN": Account(name="BTN", type=AccountType.bank, package_name=BTN),
            "Jago": Account(name="Jago", type=AccountType.bank, package_name=JAGO),
            "DANA": Account(name="DANA", type=AccountType.ewallet, package_name=DANA),
            "BCA": Account(name="BCA", type=AccountType.bank, package_name=BCA),
            "Gopay": Account(name="Gopay", type=AccountType.ewallet, package_name="com.gojek.gopay"),
        }
        s.add_all(accs.values())
        await s.commit()
        return accs


async def raw(db_sessionmaker, pkg: str, title: str, text: str = "", at: datetime = T0) -> tuple:
    async with db_sessionmaker() as s:
        r = RawNotification(package_name=pkg, title=title, text=text, posted_at=at, content_hash=f"{pkg}{title}{text}{at}")
        s.add(r)
        await s.commit()
        status = await reparse(s, r.id)
        return r.id, status


async def txs(db_sessionmaker) -> list[Transaction]:
    async with db_sessionmaker() as s:
        return list((await s.scalars(select(Transaction).order_by(Transaction.occurred_at))).all())


async def status_of(db_sessionmaker, raw_id) -> ParseStatus:
    async with db_sessionmaker() as s:
        return (await s.get(RawNotification, raw_id)).parse_status


async def test_btn_then_jago_becomes_transfer(db_sessionmaker, accounts) -> None:
    btn_id, st = await raw(db_sessionmaker, BTN, "Transfer Antar Bank Ke BUDI CONTOH  ...")
    assert st == ParseStatus.needs_amount
    jago_id, st = await raw(db_sessionmaker, JAGO, "Jago", JAGO_IN, T0 + timedelta(seconds=1))
    assert st == ParseStatus.parsed
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.amount, tx.account_id, tx.to_account_id) == (
        TransactionType.transfer, 3_000_000, accounts["BTN"].id, accounts["Jago"].id
    )
    assert (tx.raw_notification_id, tx.counter_raw_notification_id) == (btn_id, jago_id)
    assert (tx.needs_review, tx.category_id) == (False, None)
    assert await status_of(db_sessionmaker, btn_id) == ParseStatus.parsed


async def test_jago_then_btn_becomes_transfer(db_sessionmaker, accounts) -> None:
    jago_id, _ = await raw(db_sessionmaker, JAGO, "Jago", JAGO_IN, T0 + timedelta(seconds=1))
    btn_id, st = await raw(db_sessionmaker, BTN, "Transfer Antar Bank Ke BUDI CONTOH  ...")
    assert st == ParseStatus.parsed
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.account_id, tx.to_account_id) == (
        TransactionType.transfer, accounts["BTN"].id, accounts["Jago"].id
    )
    assert (tx.raw_notification_id, tx.counter_raw_notification_id) == (btn_id, jago_id)
    assert tx.needs_review is False


async def test_dana_store_then_btn_payment_becomes_transfer(db_sessionmaker, accounts) -> None:
    await raw(db_sessionmaker, DANA, "Pembayaran Masuk", "Rp50.000 diterima di Ryo Games, Service.")
    _, st = await raw(db_sessionmaker, BTN, "Payment Ryo Games Successful", at=T0 + timedelta(seconds=20))
    assert st == ParseStatus.parsed
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.amount, tx.account_id, tx.to_account_id, tx.needs_review) == (
        TransactionType.transfer, 50_000, accounts["BTN"].id, accounts["DANA"].id, False
    )


async def test_btn_without_partner_is_needs_amount(db_sessionmaker, accounts) -> None:
    _, st = await raw(db_sessionmaker, BTN, "Payment GEN MOTOR Successful")
    assert st == ParseStatus.needs_amount
    assert await txs(db_sessionmaker) == []


async def test_partner_outside_window_not_paired(db_sessionmaker, accounts) -> None:
    btn_id, _ = await raw(db_sessionmaker, BTN, "Transfer Antar Bank Ke BUDI CONTOH  ...")
    await raw(db_sessionmaker, JAGO, "Jago", JAGO_IN, T0 + timedelta(minutes=3))
    [tx] = await txs(db_sessionmaker)
    assert tx.type == TransactionType.income
    assert await status_of(db_sessionmaker, btn_id) == ParseStatus.needs_amount


async def test_two_drafts_one_income_pairs_closest(db_sessionmaker, accounts) -> None:
    far, _ = await raw(db_sessionmaker, BTN, "Transfer Antar Bank Ke BUDI CONTOH  ...")
    near, _ = await raw(db_sessionmaker, BTN, "Transfer Antar Bank Ke BUDI CONTOH - BANK JAGO ...", at=T0 + timedelta(seconds=50))
    await raw(db_sessionmaker, JAGO, "Jago", JAGO_IN, T0 + timedelta(seconds=55))
    [tx] = await txs(db_sessionmaker)
    assert tx.raw_notification_id == near
    assert await status_of(db_sessionmaker, near) == ParseStatus.parsed
    assert await status_of(db_sessionmaker, far) == ParseStatus.needs_amount


async def test_reparse_draft_without_partner_stays_needs_amount(db_sessionmaker, accounts) -> None:
    btn_id, _ = await raw(db_sessionmaker, BTN, "Payment GEN MOTOR Successful")
    async with db_sessionmaker() as s:
        assert await reparse(s, btn_id) == ParseStatus.needs_amount
    assert await txs(db_sessionmaker) == []


async def test_unpaired_dana_store_receipt_needs_review(db_sessionmaker, accounts) -> None:
    await raw(db_sessionmaker, DANA, "Pembayaran Masuk", "Rp10.000 diterima di Ryo Games, Service.")
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.merchant, tx.needs_review) == (TransactionType.income, "Ryo Games, Service", True)


async def test_paired_dana_receipt_does_not_need_review(db_sessionmaker, accounts) -> None:
    await raw(db_sessionmaker, DANA, "Pembayaran Masuk", "Rp77.000 diterima di Ryo Games, Service.")
    await raw(
        db_sessionmaker, BCA, "Catatan Finansial", "Pengeluaran sebesar IDR 77,000.00 di kategori Makanan.",
        T0 + timedelta(seconds=30),
    )
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.account_id, tx.to_account_id, tx.needs_review) == (
        TransactionType.transfer, accounts["BCA"].id, accounts["DANA"].id, False
    )


async def test_btn_without_account_fails(db_sessionmaker) -> None:
    _, st = await raw(db_sessionmaker, BTN, "Payment GEN MOTOR Successful")
    assert st == ParseStatus.failed


async def test_identical_self_transfers_same_minute_all_pair(db_sessionmaker, accounts) -> None:
    # QRIS dibatasi 10 jt: pindah 20 jt = dua transfer identik dalam menit yang sama.
    for i in range(2):
        at = T0 + timedelta(seconds=10 * i)
        await raw(db_sessionmaker, BTN, "Payment Ryo Games Successful", at=at)
        dana_id, st = await raw(db_sessionmaker, DANA, "Pembayaran Masuk", "Rp10.000.000 diterima di Ryo Games, Service.", at + timedelta(seconds=2))
        assert st == ParseStatus.parsed
    assert [(t.type, t.amount) for t in await txs(db_sessionmaker)] == [(TransactionType.transfer, 10_000_000)] * 2


@pytest.mark.parametrize("btn_first", [True, False])
async def test_btn_purchase_gopay_pairs_by_account_name(db_sessionmaker, accounts, btn_first) -> None:
    # GoPay menyebut "via BTN Internet Banking App", BTN menyebut "Pembelian GoPay": nama draf cocok nama akun.
    gopay = ("com.gojek.gopay", "Top up berhasil", "Top up Rp300.000 via BTN Internet Banking App udah masuk.", T0)
    btn = (BTN, "Pembelian GoPay Berhasil", "", T0 + timedelta(seconds=1))
    for pkg, title, text, at in (btn, gopay) if btn_first else (gopay, btn):
        await raw(db_sessionmaker, pkg, title, text, at)
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.amount, tx.account_id, tx.to_account_id, tx.needs_review) == (
        TransactionType.transfer, 300_000, accounts["BTN"].id, accounts["Gopay"].id, False
    )


async def test_btn_purchase_dana_pairs_with_dana_topup(db_sessionmaker, accounts) -> None:
    await raw(db_sessionmaker, BTN, "Pembelian Dana Berhasil")
    _, st = await raw(
        db_sessionmaker, DANA, "DANA", "Berhasil top up saldo Rp360.000 dari Bale by BTN. Lihat detailnya di sini!",
        T0 + timedelta(seconds=6),
    )
    assert st == ParseStatus.parsed
    [tx] = await txs(db_sessionmaker)
    assert (tx.type, tx.amount, tx.account_id, tx.to_account_id, tx.needs_review) == (
        TransactionType.transfer, 360_000, accounts["BTN"].id, accounts["DANA"].id, False
    )
