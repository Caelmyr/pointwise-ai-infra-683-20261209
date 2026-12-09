# Step Bench

Step Bench issues one calibration edition for a bench with a stepped excitation dial. The publisher keeps the original loading trajectories and the work orders that can use the installed profile. The receiving operator compares an independently observed later run with the printed edition and retains its receipt.

Run the publisher sample from the repository root.

```sh
python3 -B -m stepbench publisher < examples/manual.jsonl
```

Start a separate witness session with `python3 -B -m stepbench receiver`. The machine prints one JSON object per command. Forward the `printed` field from a publisher reply unchanged into a receiver `inspect` command. The [wire protocol](docs/PROTOCOL.md) documents the roles, commands, limits and replay behavior.

Run the standard library suite with `python3 -B -m unittest discover -s tests -v`. Use `docker compose run --rm -T stepbench publisher` to run the same terminal with CPython 3.11 in a container.
