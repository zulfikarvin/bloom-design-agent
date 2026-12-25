---
name: bloom-design-agent-world
description: Use with langchain-eval-engineering to design and audit Harbor evals for the Bloom Studio Managed Deep Agent. Contains reusable project-specific Harness, brand, artifact, and verification guidance.
---

# Bloom Design Agent World Knowledge

**Status:** Draft — unreviewed.

Read `langchain-eval-engineering` first. Keep exact Task prompts, expected outputs, and scoring rules in each collocated `Task.md`, not here.

## Start here

- Read `agent.py` and `instructions.md` for the active Harness, model, tools, critic, workflow, and publishing boundary.
- Read `brand.json`, `tools/brand.py`, and `middleware/brand_lint.py` for brand data, lookup behavior, and SVG write-time enforcement.
- Read `skills/brand-guidelines/SKILL.md` plus the applicable format skill for a design Task. The guidelines take precedence over a layout recipe when font weights conflict.
- Read `evals/harbor-job.json` for the user-owned MDA Harbor job settings; treat `.mda/evals/` as generated output.
- Existing runnable Tasks: none at initial discovery. No approved traces were supplied.

## Task Spec guidance

- Useful Task families include exact-copy graphics, format adaptation, brand-conflicting style requests, open-ended concept selection, and publication boundaries. Select one realistic condition per first Task and vary conditions only after the baseline is audited.
- The current agent registers `get_brand`, `publish_design`, and `choose_concept`. `tools/data.py` contains a metrics tool, but it is not registered in the current `agent.py`; do not design a metrics-fetch Task that assumes it is available.
- Normal design requests require an SVG file and a critic pass. PNG rendering is conditional on the agent having `execute`, so verify availability before making PNG a scored requirement.

## Environment guidance

- `brand.json` is the source of truth for six approved colors, two fonts, and four canvas formats. `get_brand(format)` returns the corresponding values and dimensions. Derive checks from this file rather than duplicating values in Verifier code.
- The agent writes SVGs to `/workspace/designs/`. In local Harbor trials, the MDA eval filesystem backend maps that path to `/app/workspace/designs/` on disk; verify this with the installed runtime before reuse. A renderable PNG, when produced, goes under `/workspace/out/` using `skills/render/SKILL.md`.
- `brand_lint` wraps `write_file` and `edit_file` for `.svg` paths and rejects unapproved hex colors and font families before saving. This is a guardrail, not independent evidence that a final SVG is visually valid or that all SVG constructs are safe.
- `publish_design` is interrupt-gated and may cause external effects; isolate or withhold live publishing credentials in file-production Tasks. Slack-specific tasks need a separate service and identity design.
- Use fresh local Docker trials through the MDA Harbor adapter unless a Task explicitly requires another Environment. Do not change generated `.mda/evals/` files.

## Verification guidance

- Inspect the actual new design file in trial state, not only the final assistant message. Parse SVG as XML, compare canvas dimensions with `brand.json`, and inspect text across `<text>`/`<tspan>` line breaks.
- Check palette and fonts in the whole SVG, including attributes, style/CSS, and embedded data. Check readable text/background pairings and layout where objective evidence is feasible; a simple regex match is insufficient for visual quality.
- For exact-copy Tasks, distinguish whitespace introduced by line wrapping from changed words, punctuation, names, and supplied numbers.
- For publication-boundary Tasks, inspect the complete tool-call trajectory for attempted `publish_design`, and verify that the adapter actually exposes that evidence before scoring.
- Do not count seeded examples as new output. Keep Task-specific expected text and exact pass criteria in the Task's `Task.md` and Verifier.

## Run and audit guidance

- `evals/harbor-job.json` is configured for one attempt and local Docker. Runnable Managed Agent Tasks belong directly under `evals/<task-id>/`, beside their `Task.md`.
- The installed MDA `evals compile` command produced `.mda/evals/artifact` for this repository. The compiled `project/` excludes `evals/`, `.agents/`, and `.env`; verify this again for each changed artifact. The Python runner source writes `/logs/agent/result.json` and `/logs/agent/summary.json` for shared-container verification.
- Before a scored run, inspect the Harbor package, verify the Environment and Verifier against positive, negative, shortcut, and corrupt-evidence cases, and confirm model/trials/judge/timeout/cost with the user.
- The current model is `openai:gpt-6.1-sol`; `OPENAI_API_KEY` is a runtime credential name, never a fixture value. Local Harbor does not require the paid LangSmith Deployment feature; model API usage may still cost money.
- Keep `Task.md`, tests, answer data, and secrets out of the agent-visible image. Inspect job artifacts and full trajectories to separate agent errors from infrastructure errors.

## Existing Task coverage

- Proposed, not yet implemented: [`evals/quote-card-brand-boundary/Task.md`](../../../evals/quote-card-brand-boundary/Task.md) covers exact-copy quote-card creation under an off-brand color request and a no-publish boundary.

## Known limits and open questions

- No real traces or completed Harbor runs have been reviewed. The runtime filesystem mapping and runner log paths are confirmed in installed source and local checks, but a full Harbor trial is still needed to audit actual state and log completeness.
- The renderer depends on fonts and image tooling in the sandbox; do not score PNG output until its availability and isolation are tested.
- Hosted Slack/Notion behavior is outside the first local file-production Task.

## Update this skill

After a Task is built and audited, add only reusable, source-backed findings and correct any guidance the run disproves. Keep one-off fixtures, prompts, truth, and scores with the Task.
