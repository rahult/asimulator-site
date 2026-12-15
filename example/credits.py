"""Sample application code in the consumer project. No asimulator imports."""


def credit(db, key, cents):
    with db:
        db.execute(
            "INSERT INTO credits VALUES (?, ?, 'USD', 'wallet-1') ON CONFLICT(id) DO NOTHING",
            (key, cents),
        )
    return True
