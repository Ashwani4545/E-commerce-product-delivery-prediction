# Quick Start

1. Install Python 3.11 and dependencies:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

2. Evaluate the workbook:

```bash
python -m pipelines.train
```

The current dataset does not support a useful predictor from the available pre-order features. The training script therefore does not save a model.

3. Run the API:

```bash
uvicorn api.main:app --reload
```

4. Run Streamlit in another terminal:

```bash
streamlit run app/streamlit_app.py
```

5. Open:
- API docs: http://localhost:8000/docs
- Streamlit: http://localhost:8501

The API process can run without a model, but `/ready` and `/predict` remain unavailable until a validated model artifact exists.

For Docker, tests, target definition and deployment caveats, see the root [README](../README.md) and [Deployment Guide](DEPLOYMENT.md).
