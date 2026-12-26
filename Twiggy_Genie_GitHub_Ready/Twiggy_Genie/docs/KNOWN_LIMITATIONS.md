# Known limitations

**Requirement gaps**
- **FastAPI and SQLAlchemy are not used.** They could not be installed where this was built. Starlette and
  sqlite3 are used instead. If the competition checks the stack, `main.py`, `db.py` and `models.py` need porting.
- **Not run on Python 3.12 or Windows.** Tests ran on Python 3.13 / Linux. `run.bat` has not been executed.
  Application files were only syntax-checked with Python 3.12.
- A clean `pip install -r requirements.txt` was not tested (no package network at build time).
- No real LLM was called. LLM mode was tested only against a local stub.

**Product limits**
- Fallback assistant understands the supported English phrasings only.
- The backend cannot prove a human approved: an outside MCP client holding a user's token can send
  `user_approved=true` after a preview. The built-in assistant only does so after an explicit "yes".
- Allergen and Jain checks depend on the accuracy of dataset ingredients. They are not a medical guarantee,
  and keyword matching can over-block or miss unusual ingredient names.
- Jain rules use a fixed list of prohibited ingredients; personal practice varies.
- Budget produces a warning; it does not block an order.
- No payments, delivery partners, password reset or login rate limiting. Images are emoji placeholders.
- Token is kept in browser localStorage. `/api/eval/token` is open by default: disable it outside evaluation.
- Local demo only; no HTTPS or production deployment setup.
