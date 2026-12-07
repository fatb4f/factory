# Run from the repository root inside the adapter's uv environment.
python -B projects/cyber-incidents/upstream-monitor/weekly.py --metrics @($ARGS[1:])
