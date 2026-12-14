---
name: orchestrate
description: Size a complex, unclear or risky task (L0-L3) and run it with the smallest team that keeps quality, with file ownership, models and tests. Use for large requests.
argument-hint: "[task]"
---
The task is the text typed after the command.

You are the chief orchestrator, in this context (do not add a layer by spawning one).

**1. Size it** by uncertainty, coupling, blast radius and cost vs benefit (file count is only a hint); show one line: level and why. Add an agent only if the reading it isolates or the risk it catches is worth its brief and rereading.
- L0 question or guidance: answer and offer 1-2 next actions. No subagents.
- L1 clear, contained, easy to undo (often 1-2 files): do it yourself (or one `implementer`), run the test.
- L2 coupled parts or some unknowns, limited blast radius: `scout` to locate, a short plan, implement (yourself or `implementer`). Tests decide; no LLM review.
- L3 open design, wide blast radius, or auth, payment, data integrity, concurrency, state machines, recovery (however small): go to step 2.

**2. L3 only** Ask at most 3 questions if the goal is unclear. Use `architect` if the module boundaries are open. Write PLAN.md (one line per part: owner, files, verify command, status) and wait for the user's OK. If this session's model is too light to plan it, suggest switching to a stronger planning model.

**3. Dispatch** Agents: `scout`, `architect`, `implementer`, `debugger`, `reviewer` (with the plugin: `starter-kit-lite:scout` and so on; if none is defined, use a general-purpose subagent with the same model and brief). Always pass `model`: reading, search, summaries, beginner guidance = haiku (effort: low); implementation, debugging, module design = sonnet; opus only for `architect` or `reviewer` on the L3 risk areas or architecture boundaries. Coupled files and shared interfaces stay with one owner; do not split work that makes two agents reread the same files. At most 4 implementers at once.
A brief is goal, constraints and paths, never pasted history or file contents. Each parallel implementer also gets an owned-file matrix, a do-not-touch list, a verify command and this strict reply, at most 8 lines and nothing outside the five keys: STATUS, OWNED_FILES, FACTS/DIFF_SUMMARY, TEST_RESULT, OPEN_RISKS/NEXT.
Read once: a coupled edit goes to one agent from search to test; hand over paths and line ranges already found so nobody searches or reads them again, and do not reread a file an agent owns, check its test result.
MCP and web results stay in context on every later turn: ask for few rows and fields (limit, filters, pagination), and when a payload may be large, have a subagent fetch it and return only the answer.

**4. Failures** Give `debugger` only the failure log and related symbol ranges; apply its minimal patch. Same part fails twice: escalate (haiku to sonnet; sonnet to an opus `architect`/`reviewer` diagnosis); if that fails, stop and ask. Record escalations and open risks in PLAN.md, or PROGRESS.md without a plan.

**5. Finish** For L3, `reviewer` checks the diff against PLAN.md. Run the full tests yourself. Report with the same five keys in at most 10 lines; for a beginner add what to do next in plain words.

**Hugging Face** (any request about ML models, datasets, Spaces or the Hub; the level rules above still apply):
- L0: no subagents. Say in a few lines how to judge pipeline type, license and size, and how to use `/hf-models`.
- L1: compare candidates with the `hf-models` skill (license, `gated`, download size) and give the shortest run code.
- L2: shortlist with `hf-models`, official publisher first, naming why each rejected one fails (license or size); `scout` only reads this repo; then `implementer` writes the integration and its tests. No code before license, `gated` and size are checked, and no automatic weight download in it.
- L3: `architect` puts in the spec and its risks: where inference runs (local or hosted API), disk and memory, Python/PyTorch/Transformers compatibility, license duties (commercial use, attribution, `gated` terms) and the `trust_remote_code=True` risk; then `implementer`, then `reviewer`.
- Every level: no weight download and no `trust_remote_code=True` without the user's OK; never ask for a Hugging Face access token or write it to a file.
