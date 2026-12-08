"""Read-only preview of explicitly linked records; None denotes unknown.

This does not discover records or establish that the supplied set is complete.
The declaration total covers only supplied declarations, never the invoice value.
"""
from dataclasses import dataclass
from decimal import Context, Decimal, MAX_EMAX, MIN_EMIN, localcontext

CURRENCIES = frozenset({'USD', 'EUR', 'GBP', 'CAD', 'CNY', 'HKD'})


@dataclass(frozen=True)
class Invoice:
    id: str
    currency: str | None
    total: Decimal | None


@dataclass(frozen=True)
class Declaration:
    id: str
    invoice_id: str
    currency: str | None
    amount: Decimal | None


@dataclass(frozen=True)
class InvoicePreview:
    invoice_total: Decimal | None
    declaration_total: Decimal | None
    difference: Decimal | None


def _identifier(value):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError('identifier must be a nonempty, unpadded string')


def _validate(currency, amount):
    if currency is not None and (not isinstance(currency, str) or currency not in CURRENCIES):
        raise ValueError('unsupported currency')
    if amount is not None and (not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0):
        raise ValueError('amount must be a finite nonnegative Decimal or None')
    if amount is not None and (abs(amount.as_tuple().exponent) > 10000 or
                               amount.adjusted() > 10000 or len(amount.as_tuple().digits) > 10000):
        raise ValueError('decimal magnitude or precision exceeds preview limit')


def _exact(values):
    """Sum finite Decimals without inheriting caller precision or traps."""
    exponent = min(v.as_tuple().exponent for v in values)
    top = max(v.adjusted() if v else 0 for v in values)
    precision = max(1, top - exponent + len(str(len(values))) + 2)
    # Bound resource consumption rather than silently round pathological inputs.
    if precision > 10000 or exponent < -10000 or top > 10000:
        raise ValueError('decimal magnitude or precision exceeds preview limit')
    with localcontext(Context(prec=precision, Emin=MIN_EMIN, Emax=MAX_EMAX)):
        return sum(values, Decimal(0))


def preview(invoices, declarations):
    """Return per-invoice previews for caller-supplied, explicitly linked rows.

    Missing amounts/currencies and an empty declaration set produce unknown
    totals where necessary. No FX conversion, allocation, or matching occurs.
    """
    indexed = {}
    grouped = {}
    for invoice in invoices:
        if not isinstance(invoice, Invoice):
            raise ValueError('expected Invoice')
        _identifier(invoice.id)
        _validate(invoice.currency, invoice.total)
        if invoice.id in indexed:
            raise ValueError('duplicate invoice id')
        indexed[invoice.id] = invoice
        grouped[invoice.id] = []
    seen = set()
    for declaration in declarations:
        if not isinstance(declaration, Declaration):
            raise ValueError('expected Declaration')
        _identifier(declaration.id)
        _identifier(declaration.invoice_id)
        _validate(declaration.currency, declaration.amount)
        if declaration.id in seen:
            raise ValueError('duplicate declaration id')
        seen.add(declaration.id)
        if declaration.invoice_id not in indexed:
            raise ValueError('declaration references missing invoice')
        invoice = indexed[declaration.invoice_id]
        if invoice.currency and declaration.currency and invoice.currency != declaration.currency:
            raise ValueError('invoice/declaration currency mismatch')
        grouped[invoice.id].append(declaration)
    result = {}
    for key, invoice in indexed.items():
        rows = grouped[key]
        currencies = {d.currency for d in rows if d.currency is not None}
        if len(currencies) > 1:
            raise ValueError('declarations have mixed currencies')
        total = None
        if rows and all(d.amount is not None and d.currency is not None for d in rows):
            total = _exact([d.amount for d in rows])
        difference = None
        if total is not None and invoice.total is not None and invoice.currency is not None:
            difference = _exact([invoice.total, total.copy_negate()])
        result[key] = InvoicePreview(invoice.total, total, difference)
    return result
