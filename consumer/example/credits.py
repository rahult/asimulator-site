"""Sample application code in the consumer project. No asimulator imports."""


def credit(db, key, cents, before_commit=None):
    with db:
        cursor = db.execute(
            "INSERT INTO credits VALUES (?, ?, 'USD', 'wallet-1') ON CONFLICT(id) DO NOTHING",
            (key, cents),
        )
        if not cursor.rowcount:
            # A retry is valid only if it asks for the original credit.
            row = db.execute("SELECT cents, unit, wallet FROM credits WHERE id=?", (key,)).fetchone()
            return row == (cents, "USD", "wallet-1")
        if before_commit is not None:
            before_commit()
    return True
