# Contributing

Thanks for considering a contribution.

## Before opening a pull request

1. Open an issue describing the problem or proposed change.
2. Keep changes focused and avoid committing datasets containing personal or confidential information.
3. Add or update tests for behavior changes.
4. Update the README or model documentation when assumptions, limitations, or workflows change.
5. Run the checks locally:

```bash
pip install -r requirements.txt
pytest -q
```

## Machine-learning changes

- Do not include post-outcome or target-derived fields as model features.
- Preserve chronological evaluation; do not randomly shuffle time-dependent order records.
- Compare candidate models with a simple baseline.
- Report class-aware metrics, including precision, recall, F1, balanced accuracy, and ROC-AUC.
- Do not save or describe a model as deployable unless it passes the documented acceptance criteria.
- Document dataset provenance, target semantics, split dates, and known limitations.

## Pull requests

Describe the motivation, implementation, tests run, and any change to model assumptions. Keep claims proportional to the evidence.
