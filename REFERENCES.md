# REFERENCES · NEURÍA / DAX v4.6

## DAX base

- Repository: https://github.com/SolvensAmoris/emantergia
- Frozen implementation: `src/dax_core.py`
- Version: DAX v4.5
- Git blob SHA-1 observed during integration: `146e326e6bd4a764e8094960ef25c7b434dae548`
- Policy: this repository does not write to or amend Emantergia's README or DAX v4.5.

## Criptocromo · AT-002 CAL-01

- Repository: https://github.com/SolvensAmoris/criptocromo
- Results report: `docs/AT-002-CAL-01-RESULTS.md`
- Results report Git blob SHA-1: `93015018f451f7df8850dc02d2e1a89d28da0717`
- Campaign: `CAL01-20261123-01`
- Protocol: `AT-002-CALIBRATION v0.3.0`
- Executed source commit: `defe73928bdccdc63b4cc4ccad93779b0d5e2478`
- GitHub Actions run: [45179854158](https://github.com/SolvensAmoris/criptocromo/actions/runs/45179854158)
- Artifact name: `at002-cal01-CAL01-20261123-01`
- Artifact ID: `14821100607`
- Artifact ZIP SHA-256: `6e1c005931993645e79b541e8d3c55ba9dfc616a8c3a5e90bb5016db20cd264d`
- Configuration SHA-256: `b456b4cc8fe64e2c184d163d8ef623aea6cc093351c1c6a6dfe31b83d2b0e8cd`
- Reported O result: 8,907 clipped raw activations / 10,080 node-tick values = 88.36%; 420/420 steps completed.
- Reported D result: 148 completed steps, 10 guard aborts; no post-abort trajectory is inferred.

## Interpretation boundary

`test_criptocromo.py` checks arithmetic consistency of the published aggregate and the DAX clipping-classification rule. It does not download, hash-verify, parse, or replay the original GitHub Actions ZIP or its raw JSONL traces. Therefore it is a regression against a published result, not an independent reproduction of the TypeScript experiment.

The 88.36% figure is evidence about the specific Criptocromo CAL-01 configuration and engine O. It is not a universal property of DAX, NEURÍA, water, or biological systems.
