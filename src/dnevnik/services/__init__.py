"""Poslovna logika. Ne zavisi od korisničkog interfejsa."""


class ValidationError(ValueError):
    """Greška u unetim podacima; poruka je namenjena korisniku."""

    def __init__(self, errors: list[str]):
        super().__init__("\n".join(errors))
        self.errors = errors


def clean_text(value: str | None) -> str | None:
    """Tekst bez razmaka na krajevima; prazno = None (za bazu)."""
    return (value or "").strip() or None
