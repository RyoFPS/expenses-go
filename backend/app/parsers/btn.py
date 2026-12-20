"""bale by BTN: notifikasi transaksi hanya berupa judul, tanpa nominal (D-046)."""

import re

from app.parsers.base import AmountMissing, ParseError

_PAYMENT = re.compile(r"Payment\s+(?P<name>.+?)\s+Successful", re.IGNORECASE)
_PURCHASE = re.compile(r"Pembelian\s+(?P<name>.+?)\s+Berhasil", re.IGNORECASE)  # mis. top up GoPay
# Judul bisa terpotong Android ("...  ...") dan/atau diakhiri " - BANK <bank>".
_TRANSFER = re.compile(
    r"Transfer\s+Antar\s+Bank\s+Ke\s+(?P<name>.+?)(?:\s+-\s+BANK\b.*?)?(?:\s*\.\.\.)?",
    re.IGNORECASE,
)


class BtnParser:
    package_names = {"id.co.btn.mobilebanking.android"}

    def parse(self, title: str, text: str) -> AmountMissing | None:
        title = " ".join(title.split())
        if match := _PAYMENT.fullmatch(title) or _PURCHASE.fullmatch(title) or _TRANSFER.fullmatch(title):
            return AmountMissing(merchant=match.group("name"))
        if any(word in title.casefold() for word in ("successful", "berhasil")):
            raise ParseError("format notifikasi BTN belum dikenali")
        return None
