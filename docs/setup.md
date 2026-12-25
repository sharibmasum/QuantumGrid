# Setup: cloning the repo

1. Install [Git](https://git-scm.com/downloads), Python 3.11+, and an editor (VS Code or your choice).

2. Clone the repo and move into it:

```bash
git clone https://github.com/sharibmasum/QuantumGrid
cd QuantumGrid
```

3. Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

4. Install the pinned dependencies:

```bash
pip install -r requirements.txt
```

5. Confirm your setup matches everyone else's:

```bash
pytest
```

If `pytest` passes, you're set up correctly. We run everything on simulators, so no
accounts or credentials are needed to run the code. If you ever generate an IBM Quantum
API token, it never goes in Git: set it as an environment variable, as described in
[hardware-run.md](hardware-run.md).
