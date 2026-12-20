from datetime import datetime
from typing import Literal, Protocol

from pydantic import AwareDatetime, BaseModel, Field


class ParsedTransaction(BaseModel):
    type: Literal["income", "expense", "transfer"]
    amount: int = Field(gt=0)
    merchant: str | None = None
    occurred_at: datetime | None = None  # fallback ke posted_at
    balance_after: int | None = None  # jika notifikasi memuat saldo
    counterpart_hint: str | None = None  # mis. nama akun tujuan untuk transfer
    counterpart_account_type: Literal["cash", "pocket"] | None = None
    # D-045: nama akun asal untuk pindah pocket; None = akun dari package_name.
    account_hint: str | None = None
    # Tambahan di luar PRD (lihat docs/DECISIONS.md D-016): kategori dari app bank, mis. "Makanan".
    category_hint: str | None = None
    # Tambahan di luar PRD (D-042): keterangan untuk transaksi, mis. "Pembatalan pengeluaran ...".
    note: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(ge=0, le=1)
    # D-046: income yang tetap tanpa pasangan transfer ditandai needs_review (mis. QRIS DANA dari teman).
    review_if_unpaired: bool = False


class AmountMissing(BaseModel):
    """D-046: notifikasi transaksi tanpa nominal (BTN) -> draf parse_status=needs_amount."""

    merchant: str = Field(min_length=1)


class MerchantHint(BaseModel):
    """D-047: notifikasi yang hanya menambah merchant ke pengeluaran yang sudah tercatat (QRIS myBCA)."""

    merchant: str = Field(min_length=1)
    amount: int = Field(gt=0)
    occurred_at: AwareDatetime


class ParseError(Exception):
    """Notifikasi tampak seperti transaksi tetapi formatnya tidak dikenali -> parse_status=failed."""


class Parser(Protocol):
    package_names: set[str]

    def parse(self, title: str, text: str) -> ParsedTransaction | AmountMissing | MerchantHint | None:
        """Kembalikan None untuk notifikasi non-transaksi (promo, OTP, info)."""
        ...
