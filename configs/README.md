# configs/

One JSON file per use case, recording the default parameter values its script
in `scripts/` uses. Each file carries `_description` and `_source` keys (keys
beginning with `_` are ignored when the file is loaded).

Pass one with `--config`:

```
env/bin/python scripts/use_case_1_cofold_predict.py \
    --config configs/use_case_1_config.json --input <job.json> --out_dir <dir>
```

Precedence is: explicit CLI flag > `--config` file > the script's
`DEFAULT_CONFIG`.

Two places where these defaults differ from OpenDDE's own CLI defaults, both
inherited from the `examples/` demos they were extracted from:

- use cases 1, 2 and 3 use `sample 1` / `step 25` rather than OpenDDE's
  `sample 5` / `step 200`, so the demo inputs finish in seconds. Raise both for
  production.
- use case 1 has `use_msa false`, which keeps the run offline; OpenDDE's CLI
  default is true.

Use case 4 keeps `sample 5` / `step 200`: design quality degrades sharply
below that.
