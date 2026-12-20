"""Observed GoPay, Jago, and OVO payments and DANA Bisnis receipts."""

import re

from app.parsers.amount import parse_amount
from app.parsers.base import ParsedTransaction, ParseError

_GOPAY_PAYMENT = re.compile(
    r"Mantaap,\s+kamu\s+barusan\s+bayar\s+(?P<amount>Rp\s*[\d.,]+)\s+ke\s+(?P<merchant>.+)\.",
    re.DOTALL,
)
# "via GoPay" (VA) atau "via BTN Internet Banking App" (sejak 2026-12)
_GOPAY_TOPUP = re.compile(r"Top\s+up\s+(?P<amount>Rp\s*[\d.,]+)\s+via\s+\S.*?\s+udah\s+masuk\.")
_GOPAY_SALDO_PAYMENT = re.compile(
    r"Kamu\s+baru\s+aja\s+bayar\s+(?P<amount>Rp\s*[\d.,]+)\s+ke\s+"
    r"(?P<merchant>.+?)\s+pake\s+GoPay\s+Saldo\.",
    re.DOTALL,
)
# "diterima DANA Bisnis." (lama) atau "diterima di <nama toko QRIS>." (sejak 2026-12)
_DANA_RECEIPT = re.compile(r"(?P<amount>Rp\s*[\d.,]+)\s+diterima\s+(?:DANA\s+Bisnis|di\s+(?P<store>\S.*?))\.")
# Top up saldo DANA dari app bank, mis. "... dari Bale by BTN. Lihat detailnya di sini!"
_DANA_TOPUP = re.compile(
    r"Berhasil\s+top\s+up\s+saldo\s+(?P<amount>Rp\s*[\d.,]+)\s+dari\s+\S.*?\.(?:\s+Lihat\s+detailnya\s+di\s+sini!)?",
    re.DOTALL,
)
_JAGO_PAYMENT = re.compile(
    r"You\s+have\s+paid\s+(?P<amount>Rp\s*[\d.,]+)\s+to\s+(?P<merchant>.+?)\.\s+"
    r"Need\s+help\?\s+Contact\s+Tanya\s+Jago\s+at\s+1500\s+746\.",
    re.DOTALL,
)
_JAGO_RECEIVED = re.compile(
    r"(?P<merchant>.+?)\s+has\s+sent\s+(?P<amount>Rp\s*[\d.,]+)\s+to\s+you\.\s+"
    r"Need\s+help\?\s+Contact\s+Tanya\s+Jago\s+at\s+1500\s+746\.",
    re.DOTALL,
)
# "...from your Main Pocket Pocket to your GoPay Simpanan Pocket." -> nama pocket + " Pocket"
_JAGO_POCKET_MOVE = re.compile(
    r"(?P<amount>Rp\s*[\d.,]+)\s+has\s+been\s+moved\s+from\s+your\s+(?P<src>.+)\s+Pocket\s+"
    r"to\s+your\s+(?P<dst>.+)\s+Pocket\.",
    re.DOTALL,
)
_OVO_PAYMENT = re.compile(
    r"Yay,\s+pembayaran\s+sebesar\s+(?P<amount>Rp\s*[\d.,]+)\s+di\s+"
    r"(?P<merchant>.+?)\s+telah\s+berhasil\s+🥳✨",
    re.DOTALL,
)


class GopayParser:
    package_names = {"com.gojek.gopay"}

    def parse(self, title: str, text: str) -> ParsedTransaction | None:
        title, body = title.strip(), text.strip()
        # shortcut: only this top-up alert creates income; add event-level dedup if the other variant can arrive alone.
        if title == "Top up berhasil":
            match = _GOPAY_TOPUP.fullmatch(body)
            if match is None:
                raise ParseError("format top up GoPay belum dikenali")
            amount = parse_amount(match.group("amount"))
            return ParsedTransaction(
                type="income", amount=amount.rupiah, confidence=0.95 if amount.exact else 0.5
            )
        if title not in ("Pembayaran berhasil!", "Pembayaran berhasil"):
            return None
        pattern = _GOPAY_PAYMENT if title == "Pembayaran berhasil!" else _GOPAY_SALDO_PAYMENT
        match = pattern.fullmatch(body)
        if match is None:
            raise ParseError("format pembayaran GoPay belum dikenali")
        amount = parse_amount(match.group("amount"))
        return ParsedTransaction(
            type="expense",
            amount=amount.rupiah,
            merchant=" ".join(match.group("merchant").split()),
            confidence=0.95 if amount.exact else 0.5,
        )


class DanaParser:
    package_names = {"id.dana"}

    def parse(self, title: str, text: str) -> ParsedTransaction | None:
        if title.strip() == "DANA":  # judul ini juga dipakai promo/info -> selain top up diabaikan
            topup = _DANA_TOPUP.fullmatch(text.strip())
            if topup is None:
                return None
            amount = parse_amount(topup.group("amount"))
            return ParsedTransaction(type="income", amount=amount.rupiah, confidence=0.95 if amount.exact else 0.5)
        if title.strip() != "Pembayaran Masuk":
            return None
        match = _DANA_RECEIPT.fullmatch(text.strip())
        if match is None:
            raise ParseError("format pembayaran masuk DANA Bisnis belum dikenali")
        amount = parse_amount(match.group("amount"))
        store = match.group("store")
        return ParsedTransaction(
            type="income",
            amount=amount.rupiah,
            merchant=" ".join(store.split()) if store else None,
            review_if_unpaired=store is not None,
            confidence=0.95 if amount.exact else 0.5,
        )


def _jago_pocket_account(pocket: str) -> str | None:
    pocket = " ".join(pocket.split())
    return None if pocket.casefold() == "main pocket" else f"Jago {pocket}"


class JagoParser:
    package_names = {"com.jago.digitalBanking"}

    def parse(self, title: str, text: str) -> ParsedTransaction | None:
        if title.strip() != "Jago":
            return None
        body = text.strip()
        if move := _JAGO_POCKET_MOVE.fullmatch(body):
            amount = parse_amount(move.group("amount"))
            return ParsedTransaction(
                type="transfer",
                amount=amount.rupiah,
                # pocket tujuan masuk dedup_hash: dua pindahan senilai di menit yang sama tetap dua
                merchant=" ".join(move.group("dst").split()),
                account_hint=_jago_pocket_account(move.group("src")),
                counterpart_hint=_jago_pocket_account(move.group("dst")),
                counterpart_account_type="pocket",
                confidence=0.95 if amount.exact else 0.5,
            )
        match = _JAGO_PAYMENT.fullmatch(body)
        tx_type = "expense"
        if match is None:
            match, tx_type = _JAGO_RECEIVED.fullmatch(body), "income"
        if match is None and "rp" not in body.casefold():
            return None  # info akun/pocket/keamanan, bukan transaksi
        if match is None:
            raise ParseError("format pembayaran Jago belum dikenali")
        amount = parse_amount(match.group("amount"))
        return ParsedTransaction(
            type=tx_type,
            amount=amount.rupiah,
            merchant=" ".join(match.group("merchant").split()),
            confidence=0.95 if amount.exact else 0.5,
        )


class OvoParser:
    package_names = {"ovo.id"}

    def parse(self, title: str, text: str) -> ParsedTransaction | None:
        if title.strip() != "OVO":
            return None
        match = _OVO_PAYMENT.fullmatch(text.strip())
        if match is None:
            raise ParseError("format pembayaran OVO belum dikenali")
        amount = parse_amount(match.group("amount"))
        return ParsedTransaction(
            type="expense",
            amount=amount.rupiah,
            merchant=" ".join(match.group("merchant").split()),
            confidence=0.95 if amount.exact else 0.5,
        )
