"""D-047: notifikasi "Pembayaran QRIS Berhasil" myBCA mengisi merchant pengeluaran BCA."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.timeutil import JAKARTA
from app.models import Account, RawNotification, Transaction
from app.models.enums import AccountType, ParseStatus
from app.parsers import MerchantHint, ParseError
from app.parsers.bca import BcaParser
from app.services.processing import reparse

S = json.loads((Path(__file__).parent / "fixtures" / "bca" / "qris.json").read_text(encoding="utf-8"))
BCA = S["qris"]["package_name"]
QRIS_AT = datetime(2026, 12, 16, 20, 20, 10, tzinfo=JAKARTA)


def qris_text(amount: str = "IDR IDR 27,000.00", at: str = "16 Desember 2026 20:20:10") -> str:
    return f"Transaksi pembayaran QRIS di SPBU 34.169.34 CIKARETQ sebesar {amount} pada {at} telah berhasil diproses."


@pytest.mark.parametrize("amount", ["IDR IDR 27,000.00", "IDR 27,000.00"])
def test_qris_parses_merchant_hint(amount) -> None:
    hint = BcaParser().parse(S["qris"]["title"], qris_text(amount))
    assert hint == MerchantHint(merchant="SPBU 34.169.34 CIKARETQ", amount=27_000, occurred_at=QRIS_AT)


def test_qris_unknown_body_fails() -> None:
    with pytest.raises(ParseError):
        BcaParser().parse("Pembayaran QRIS Berhasil", "Format QRIS yang belum dikenal")


@pytest.fixture
async def bca(db_sessionmaker) -> Account:
    async with db_sessionmaker() as s:
        acc = Account(name="BCA", type=AccountType.bank, package_name=BCA)
        s.add(acc)
        await s.commit()
        return acc


async def ingest(db_sessionmaker, title: str, text: str, at: datetime) -> tuple:
    async with db_sessionmaker() as s:
        raw = RawNotification(package_name=BCA, title=title, text=text, posted_at=at, content_hash=f"{title}{text}{at}")
        s.add(raw)
        await s.commit()
        return raw.id, await reparse(s, raw.id)


async def expense(db_sessionmaker, at: datetime, amount: str = "27,000.00") -> tuple:
    return await ingest(db_sessionmaker, "Catatan Finansial", f"Pengeluaran sebesar IDR {amount} di kategori Transportasi.", at)


async def qris(db_sessionmaker, at: datetime = QRIS_AT + timedelta(seconds=36), **kw) -> tuple:
    return await ingest(db_sessionmaker, "Pembayaran QRIS Berhasil", qris_text(**kw), at)


async def all_tx(db_sessionmaker) -> list[Transaction]:
    async with db_sessionmaker() as s:
        return list((await s.scalars(select(Transaction).order_by(Transaction.occurred_at))).all())


async def test_expense_then_qris_sets_merchant(db_sessionmaker, bca) -> None:
    await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=6))
    qris_id, st = await qris(db_sessionmaker)
    assert st == ParseStatus.parsed
    [tx] = await all_tx(db_sessionmaker)
    assert (tx.type.value, tx.amount, tx.merchant, tx.counter_raw_notification_id) == (
        "expense", 27_000, "SPBU 34.169.34 CIKARETQ", qris_id
    )


async def test_qris_before_expense_enriches_later(db_sessionmaker, bca) -> None:
    qris_id, st = await qris(db_sessionmaker, at=QRIS_AT + timedelta(seconds=1))
    assert st == ParseStatus.ignored
    await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=30))
    [tx] = await all_tx(db_sessionmaker)
    assert (tx.merchant, tx.counter_raw_notification_id) == ("SPBU 34.169.34 CIKARETQ", qris_id)
    async with db_sessionmaker() as s:
        assert (await s.get(RawNotification, qris_id)).parse_status == ParseStatus.parsed


async def test_qris_enriches_closest_expense(db_sessionmaker, bca) -> None:
    await expense(db_sessionmaker, QRIS_AT - timedelta(seconds=90))
    await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=5))
    await qris(db_sessionmaker)
    far, near = await all_tx(db_sessionmaker)
    assert (far.merchant, near.merchant) == (None, "SPBU 34.169.34 CIKARETQ")


async def test_qris_reparse_is_idempotent(db_sessionmaker, bca) -> None:
    await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=6))
    qris_id, _ = await qris(db_sessionmaker)
    await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=70))  # menit berbeda: bukan duplikat dedup
    async with db_sessionmaker() as s:
        assert await reparse(s, qris_id) == ParseStatus.parsed
    assert [t.merchant for t in await all_tx(db_sessionmaker)] == ["SPBU 34.169.34 CIKARETQ", None]


async def test_qris_without_expense_is_ignored(db_sessionmaker, bca) -> None:
    await expense(db_sessionmaker, QRIS_AT, amount="28,000.00")
    _, st = await qris(db_sessionmaker)
    assert st == ParseStatus.ignored
    [tx] = await all_tx(db_sessionmaker)
    assert tx.merchant is None


async def test_broken_ignored_raw_does_not_block_expense(db_sessionmaker, bca) -> None:
    # Raw yang di-ignore oleh parser lama dan kini tak valid (nominal 0) tidak boleh menggagalkan pengeluaran baru.
    async with db_sessionmaker() as s:
        s.add(RawNotification(
            package_name=BCA, title="Pembayaran QRIS Berhasil", text=qris_text(amount="IDR 0.00"),
            posted_at=QRIS_AT, content_hash="broken", parse_status=ParseStatus.ignored,
        ))
        await s.commit()
    _, st = await expense(db_sessionmaker, QRIS_AT + timedelta(seconds=6))
    assert st == ParseStatus.parsed
    assert len(await all_tx(db_sessionmaker)) == 1
