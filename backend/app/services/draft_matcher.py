"""D-046: pasangkan draf tanpa nominal (BTN) dengan uang masuk bernama sama di akun lain.

Pindah uang ke rekening sendiri (BTN -> Jago, BTN -> QRIS DANA Bisnis) hanya bernominal di sisi
penerima. Draf dan income dari notifikasi dengan nama cocok dalam jendela transfer_matcher.WINDOW
digabung menjadi satu transfer; nominal, waktu, dan merchant diambil dari income.
"""

import logging
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account, RawNotification, Transaction
from app.models.enums import ParseStatus, TransactionSource, TransactionType
from app.parsers import AmountMissing, ParseError, get_parser
from app.services.transfer_matcher import WINDOW

logger = logging.getLogger(__name__)


def _normalize(name: str) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", name.casefold()).split())


def names_match(a: str | None, b: str | None) -> bool:
    """Sama, atau salah satunya awalan yang lain pada batas kata ("ryo games" ~ "ryo games service")."""
    short, long = sorted((_normalize(a or ""), _normalize(b or "")), key=len)
    return bool(short) and (long == short or long.startswith(short + " "))


def _matches(name: str | None, income: Transaction, account_name: str) -> bool:
    # Merchant income (pengirim Jago, toko QRIS DANA) atau nama akunnya ("Pembelian GoPay" -> akun GoPay).
    return names_match(name, income.merchant) or names_match(name, account_name)


def _draft_name(raw: RawNotification) -> str | None:
    parser = get_parser(raw.package_name)
    try:
        parsed = parser.parse(raw.title, raw.text) if parser else None
    except ParseError:
        return None
    return parsed.merchant if isinstance(parsed, AmountMissing) else None


def _to_transfer(income: Transaction, raw: RawNotification, account: Account) -> None:
    income.counter_raw_notification_id = income.raw_notification_id
    income.raw_notification_id = raw.id
    income.to_account_id = income.account_id
    income.account_id = account.id
    income.type = TransactionType.transfer
    income.category_id = None
    income.needs_review = False
    # Tak ada jalur insert yang menghasilkan hash (BTN, transfer); hash ulang hanya bisa bertabrakan
    # saat ada dua pindahan identik dalam satu menit. Raw sudah terikat lewat raw/counter_raw.
    income.dedup_hash = None


async def pair_draft(
    session: AsyncSession, raw: RawNotification, name: str, account: Account
) -> Transaction | None:
    """Draf baru/diparse ulang: cari income notifikasi terdekat bernama cocok di akun lain."""
    candidates = await session.execute(
        select(Transaction, Account.name)
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Transaction.type == TransactionType.income,
            Transaction.source == TransactionSource.notification,
            Transaction.account_id != account.id,
            Transaction.occurred_at.between(raw.posted_at - WINDOW, raw.posted_at + WINDOW),
        )
        .order_by(func.abs(func.extract("epoch", Transaction.occurred_at - raw.posted_at)), Transaction.id)
        .with_for_update(of=Transaction)
    )
    for income, account_name in candidates:
        if _matches(name, income, account_name):
            _to_transfer(income, raw, account)
            await session.flush()
            logger.info("draft paired raw=%s tx=%s", raw.id, income.id)
            return income
    return None


async def pair_income(session: AsyncSession, income: Transaction) -> Transaction | None:
    """Income notifikasi baru: cari draf needs_amount terdekat bernama cocok dari akun lain."""
    if income.type != TransactionType.income or income.source != TransactionSource.notification:
        return None
    drafts = await session.scalars(
        select(RawNotification)
        .where(
            RawNotification.parse_status == ParseStatus.needs_amount,
            RawNotification.posted_at.between(income.occurred_at - WINDOW, income.occurred_at + WINDOW),
        )
        .order_by(func.abs(func.extract("epoch", RawNotification.posted_at - income.occurred_at)), RawNotification.id)
        .with_for_update()
    )
    income_account = await session.get(Account, income.account_id)
    assert income_account is not None
    for raw in drafts:
        if not _matches(_draft_name(raw), income, income_account.name):
            continue
        account = await session.scalar(
            select(Account).where(Account.package_name == raw.package_name, Account.is_active.is_(True))
        )
        if account is None or account.id == income.account_id:
            continue
        _to_transfer(income, raw, account)
        raw.parse_status, raw.parse_error = ParseStatus.parsed, None
        await session.flush()
        logger.info("income paired raw=%s tx=%s", raw.id, income.id)
        return income
    return None
