# Contributing to ContribRadar

Thanks for your interest. ContribRadar scores open-source issues with transparent, named signals so a contributor can see *why* an issue was recommended. Contributions that keep that transparency intact are welcome.

## Setup

```bash
git clone https://github.com/AtharvaAher26/contribradar.git
cd contribradar
pip install -r requirements-dev.txt
```

## Run the tests

```bash
python -m pytest
```

The full suite (39 tests) must pass before a change is proposed. If you add behaviour, add a test for it.

## Ground rules

- **Scoring stays explainable.** Every score comes from named signals with visible weights. No black-box scoring, no hidden boosts.
- **Warnings are features.** Claim-collision and thin-description warnings exist to protect contributors from wasted effort — don't remove them to make output look cleaner.
- **Small, focused changes.** One concern per pull request, with a short description of what changed and why.
- **No new runtime dependencies** without discussion in an issue first.

## Reporting a problem

Open an issue with the repository and issue you scored, the score ContribRadar produced, and what you expected instead.
