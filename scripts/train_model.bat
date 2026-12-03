@echo off
cd /d "%~dp0.."
python -m pipelines.train --data data/ecommerce_orders_processed.xlsx
echo.
echo Evaluation complete. Check reports\model_evaluation.md.
echo A model is saved only if it passes the validation thresholds.
pause
