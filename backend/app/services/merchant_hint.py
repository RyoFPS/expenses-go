"""D-047: pasang nama toko dari notifikasi pelengkap (QRIS myBCA) ke pengeluaran notifikasi yang ada.

Notifikasi pelengkap tidak pernah membuat transaksi. Pengeluaran yang cocok: akun sama, nominal sama,
belum ber-merchant, belum punya counter raw, jam dalam transfer_matcher.WINDOW; terdekat dulu.
Raw pelengkap dicatat di counter_raw_notification_id agar reparse idempoten.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account, RawNotification, Transaction
from app.models.enums import ParseStatus, TransactionSource, TransactionType
from app.parsers import MerchantHint, ParseError, get_parser
from app.services.transfer_matcher import WINDOW

# Raw pelengkap tiba ±30 dtk setelah jam transaksinya; beri kelonggaran di atas WINDOW.
_RAW_SLACK = timedelta(minutes=1)


def _attach(tx: Transaction, raw: RawNotification, hint: MerchantHint) -> None:
    tx.merchant = hint.merchant
    tx.counter_raw_notification_id = raw.id


async def apply_hint(
    session: AsyncSession, raw: RawNotification, hint: MerchantHint, account: Account
) -> Transaction | None:
    tx = await session.scalar(
        select(Transaction)
        .where(
            Transaction.account_id == account.id,
            Transaction.type == TransactionType.expense,
            Transaction.source == TransactionSource.notification,
            Transaction.amount == hint.amount,
            Transaction.merchant.is_(None),
            Transaction.counter_raw_notification_id.is_(None),
            Transaction.occurred_at.between(hint.occurred_at - WINDOW, hint.occurred_at + WINDOW),
        )
        .order_by(func.abs(func.extract("epoch", Transaction.occurred_at - hint.occurred_at)), Transaction.id)
        .limit(1)
        .with_for_update()
    )
    if tx is not None:
        _attach(tx, raw, hint)
        await session.flush()
    return tx


async def apply_pending_hint(session: AsyncSession, tx: Transaction) -> Transaction | None:
    """Pengeluaran baru tanpa merchant: cari raw pelengkap yang datang lebih dulu (status ignored)."""
    if (
        tx.type != TransactionType.expense
        or tx.source != TransactionSource.notification
        or tx.merchant
        or tx.counter_raw_notification_id
    ):
        return None
    account = await session.get(Account, tx.account_id)
    parser = get_parser(account.package_name) if account and account.package_name else None
    if parser is None:
        return None
    span = WINDOW + _RAW_SLACK
    raws = await session.scalars(
        select(RawNotification)
        .where(
            RawNotification.package_name == account.package_name,
            RawNotification.parse_status == ParseStatus.ignored,
            RawNotification.posted_at.between(tx.occurred_at - span, tx.occurred_at + span),
        )
        .order_by(func.abs(func.extract("epoch", RawNotification.posted_at - tx.occurred_at)), RawNotification.id)
        .with_for_update()
    )
    for raw in raws:
        try:
            hint = parser.parse(raw.title, raw.text)
        except (ParseError, ValueError):  # raw lama tak valid tidak boleh menggagalkan pengeluaran ini
            continue
        if (
            isinstance(hint, MerchantHint)
            and hint.amount == tx.amount
            and abs(hint.occurred_at - tx.occurred_at) <= WINDOW
        ):
            _attach(tx, raw, hint)
            raw.parse_status, raw.parse_error = ParseStatus.parsed, None
            await session.flush()
            return tx
    return None
