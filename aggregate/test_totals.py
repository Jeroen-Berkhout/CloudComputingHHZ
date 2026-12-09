# Checks the final result of a pipeline run against the original notebook.
# Run it after the aggregator has finished:  pytest aggregate/test_totals.py

import subprocess

# Total number of events that pass the cuts in the original notebook (HZZAnalysis.ipynb),
# found by adding up every "nOut" it printed.
NOTEBOOK_TOTAL = 239883


def get_aggregator_log():
    result = subprocess.run(["kubectl", "logs", "job/aggregate"], capture_output=True, text=True)
    return result.stdout


def count_events(log):
    # For every file it receives, the aggregator prints a line like:
    #   [12/40] Data: 175 events
    total = 0
    for line in log.splitlines():
        if line.endswith(" events"):
            words = line.split()      # ["[12/40]", "Data:", "175", "events"]
            total += int(words[-2])   # the number just before "events"
    return total


def test_total_events_match_notebook():
    log = get_aggregator_log()

    total = count_events(log)

    assert total == NOTEBOOK_TOTAL
