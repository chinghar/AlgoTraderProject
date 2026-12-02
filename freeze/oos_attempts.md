# Out-of-sample run attempts

This file is not part of the freeze record (D41), so writing it does not change any frozen hash.

## Attempt 1: failed before any out-of-sample data was pulled

- Lock contents: `{"started_utc": "2026-12-02T09:52:49+00:00", "freeze_created_utc": "2026-12-02T09:43:34+00:00", "git_head": "40a584182b3991d10ff55eb761159da5d7e1aca3"}`
- Cause: the network blocked WRDS port 9737, so `wrds.Connection` could not connect. It then fell back to an interactive username prompt, and the background job exited with `EOFError` inside `sealed_runner.load_raw`.
- No file dated 2015 or later was written to `data/raw`, and no return, estimate or statistic after 2014 was computed or seen.
- With the author's explicit approval (2026-12-02), `freeze/oos_run.lock` was deleted so that the run could be started again on a working network. The freeze record was not changed.
