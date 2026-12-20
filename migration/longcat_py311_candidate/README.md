# LongCat Python 3.11 migration — REVIEW CANDIDATE ONLY

This directory is an isolated checkout-shaped candidate. Active `preflight/`,
production memory, existing plans and all authorizations remain unchanged.
Both copied command-line interfaces block build/download/generate/run operations
even with `--execute`. Nothing here promotes a model or authorizes cloud activity.

Runtime: Python 3.11.18; Modal 1.7.0; identical original 91 LongCat versions;
25 explicitly pinned SDK-only packages; exact accepted 42-package Ubuntu closure;
official FA 2.7.4.post1 wheel SHA-256
`58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05`.
No publisher-signed checksum or public attestation was available. The local hash
pins a GitHub official-release download, not independently authenticated build provenance.

The runtime installer downloads only hash-pinned official system/runtime artifacts,
checks them before use, installs the unchanged package versions without source
builds, and runs the unmodified original probe. No models are baked into the image.
The original BF16/eight-step/736x1248/four-segment/25FPS recipe, both adapters,
conditioning, seed and delivery checks are unchanged. No attention fallback.

## Safe local review commands

**Change into this candidate directory first.** Its explicit `preflight` namespace
must be selected, not the active project's namespace. Use `-B` throughout.

```powershell
Set-Location C:\Users\ctrld\OneDrive\Documents\AI-Video-System\migration\longcat_py311_candidate
python -B tools/seal_candidate.py
python -B -m preflight.step3c4 audit
python -B -m preflight.longcat_cost validate --plan plans/image.json
python -B -m unittest preflight.step3c4.tests.test_runtime preflight.longcat_cost.test_cost -v
python -B -m unittest discover -s tests -v
```

The regression run recorded in `evidence/` uses the retained **Linux Python
3.11.18 / SDK 1.7.0**, no network namespace and no GPU nodes, rather than assuming
the Windows host interpreter validates native Linux imports. `tools/local_validate.py`
records the exact isolated commands, cache checks and candidate CPU probe.
It neither installs packages nor builds a container. See the root report in
`../../docs/longcat-runtime-migration-candidate.md` for actual results and limits.

`tools/seal_candidate.py` refreshes only this review candidate's payload hashes,
three proposed plans and **unapproved** templates. It does not read or copy the
consumed authorization. Changing source requires resealing and new review.
Never copy a synthetic test approval into any real authorization.

## Subsequent stages: proposed, not executable authorizations

`validation-stages.json` specifies CPU image preparation, H200 native/BF16
diagnostics, CPU model caching, H200 model loading, and one first video. Each
requires its own future fresh approval, successful predecessor receipts,
resource termination and reconciled billing. Missing inputs/receipts stay null.
No automatic stage progression or retries. The H200 numerical diagnostic is
prepared but has **not** run; its CLI also refuses execution while under review.
The load-only stage needs a reviewed wrapper before execution; it is a plan,
not a tested model-loader claim. The unchanged first-generation runner is retained.

Budgets are gross planning ceilings, not hard invoice guarantees or measured
generation costs. Timeouts do not prevent every platform replacement allocation.
The paid spend limit and credits are not treated as zero-billing guarantees.
There is no deployment, warm pool, local Docker/registry requirement or model download here.
