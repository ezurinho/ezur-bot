# moved

This project now lives inside **ezur-bot**, with its git history:

    https://github.com/ezurinho/ezur-bot/tree/master/trading/pares

Run the tests and the lint from that folder (`uv run --extra dev pytest -q`,
`uv run --extra dev ruff check .`). The root `ci` workflow of ezur-bot has a
`trading` job that runs them.

This checkout is kept as an archive. It is not deleted, and it does not get
new work.
