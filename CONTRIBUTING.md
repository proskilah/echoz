# Contributing to Echoz

Thanks for your interest in improving Echoz!

## Reporting bugs and ideas

Use the [issue templates](https://github.com/proskilah/echoz/issues/new/choose). For bugs, please include
your Echoz version and the `echoz.log` file (Settings → About → *Open data folder*).

## Development setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements-dev.txt
python run_echoz.py --demo      # simulated audio, works on any OS
pytest -q
```

## Pull requests

- Keep changes focused; one feature or fix per PR.
- Add or update tests in `tests/` (Windows-only tests are skipped on other platforms and run in CI).
- New UI text goes in `echoz/i18n.py` in **both** Spanish and English.
- CI must be green: it runs the full test suite on Windows and builds `Echoz.exe`.

By contributing you agree that your contributions are licensed under the [MIT License](LICENSE).
