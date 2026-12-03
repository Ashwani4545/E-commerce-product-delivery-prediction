@echo off
cd /d "%~dp0.."
python -m pipelines.train --data data/ecommerce_orders_clean.csv
pause
