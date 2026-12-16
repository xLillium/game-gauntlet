# Round receipts and publication

Store each manifest in private temporary storage. Prepare one key per cycle, round and group at `<private>/tmp/cycle-<N>-round-<R>-group-<G>.key.json`. Use a fresh candidate directory for each call. Hand only the candidate paths and the neutral questions to the Judge. Keep the reveal, expected result and historical references private. Delete keys after the matching receipts are verified.

## Example of a first round

```json
{
  "cycle": 7,
  "round": 1,
  "title": "Orchard foliage",
  "gateMode": "still-views",
  "sweep": true,
  "scout": {"views": ["lane", "valley", "gate", "path"], "reads": ["src/trees.js"]},
  "baseCommit": "<full baseline SHA>",
  "candidateCommit": "<full reviewed SHA>",
  "directorThreadId": "<thread>",
  "builderThreadId": "<thread>",
  "models": {"director": "<provider/model/effort>", "builder": "<provider/model/effort>"},
  "judges": [
    {"threadId": "<thread>", "model": "<provider/model/effort>", "views": [1],
     "verdict": "POLISH", "score": 5, "feedback": "Leaves clip the gate."}
  ],
  "verdict": "POLISH", "score": "5/10", "winner": "AFTER",
  "summary": "Better silhouette, local clipping at the gate.",
  "views": [{"label": "Gate", "before": "/captures/b.png", "after": "/captures/a.png",
             "win": "Silhouette", "caveat": "Leaf clipping"}],
  "evidence": {"afterPerf": "/checks/perf_report.json", "budget": "/checks/budget.json"}
}
```

Thread IDs are the usage join keys. Include native run IDs when known. Use absolute evidence paths. Keep raw reports, previous noise attempts, diagnostics and recorded settings as additional named `evidence` files. When the quick hook is enabled attach `afterPerf` to every round. For `perf-verify`, supply both `beforePerf` and `afterPerf` from the same full profile. For `motion-clip` or `audio-tap`, include a `media` array with `type` of `video` or `audio`, `label`, `before` and `after` paths. For `playtest-verify` attach the clip, regression views and scorecards. The gallery needs views or media. Keep private details out of display fields.

Record every scouting read, including repeats. If the selection budget needs an exception add `scout.exception` with the exact reason and scope. List one-based view indices for every sweep group. Each view belongs to exactly one group. Every group must clear the gate. The lowest score and all reported regressions govern the cycle.

## Write order

1. Before sending the warm repair or overwriting files run `python scripts/record_cycle_archive.py --private-dir <private> --manifest <round1> --receipt-only`. Require success. This stores original matched files and SHA-256 hashes under `runs/cycle-N/round-1/`. Immutable replays must match exactly.
2. Save the final round using the same command without `--receipt-only`. Set `round` to 2 only after a repair. Include `--no-deploy` for local use. A second polish request is invalid. If measurements fail before judging, retain diagnostics and report the failed check without fabricating a Judge.
3. For a rescue, supply a new complete manifest for the original cycle with `"event":"rescue"`, `rescuedInCycle`, the new candidate SHA and matched evidence. Supply a separate `{"cycle":7,"event":"release","releaseTag":"v1.0.0"}` after publication. Extra release evidence, such as a final full report, can be attached in `evidence`. Neither event changes earlier receipts.
4. Verify the gallery locally with `python scripts/record_cycle_archive.py --private-dir <private> --dry-run-deploy`. The uploader renders new HTML and stages only referenced display media, crawler rules and ignore rules. Never deploy a private checkout or the raw cycles directory. Keep gallery authentication enabled.

An older manifest without `round` is retained by content hash. The archive snapshots existing gallery evidence before a replacement. Legacy records can have incomplete provenance. Never infer a missing historical verdict from a polished result.
