"""Currency-aware Excel number-format helper shared by the export generators (AT-200)."""

from babel.numbers import get_currency_symbol


def currency_number_format(currency: str) -> str:
    """Build an Excel number-format string using this currency's symbol.

    The symbol is quoted (e.g. ``'"$"#,##0.00'``) so Excel treats it as a
    literal string rather than trying to interpret it as a format token —
    this matters for symbols such as "kr" or "zł" that could otherwise
    collide with Excel's built-in format syntax.
    """
    symbol = get_currency_symbol(currency, locale="de_DE")
    return f'"{symbol}"#,##0.00'
