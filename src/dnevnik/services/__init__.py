"""Poslovna logika. Ne zavisi od korisničkog interfejsa."""


class ValidationError(ValueError):
    """Greška u unetim podacima; poruka je namenjena korisniku."""

    def __init__(self, errors: list[str]):
        super().__init__("\n".join(errors))
        self.errors = errors
