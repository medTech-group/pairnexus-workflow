# Glossary

The kit's words and building words; a project's `GLOSSARY.md` stays its own.

## Building words

### Repository

Your project's files on GitHub, with every change's history.

**Why it matters to you:** everything Claude builds lives there.

### Branch

A copy of the [repository](#repository)'s files, to change apart from the finished version.

**Why it matters to you:** your project stays as it was until the change is ready.

### `main`

The [branch](#branch) holding your project's finished version; some projects rename it.

**Why it matters to you:** what is on `main` is what you have.

### Commit

One saved step of a change on a [branch](#branch), noting what it does.

**Why it matters to you:** each step can be undone on its own.

### Pull request (PR)

A request to bring a [branch](#branch)'s changes into [`main`](#main). Each one the kit opens starts with "In plain words": what changes for you, how to try it, what could go wrong.

**Why it matters to you:** you see what Claude did and decide if it goes in.

### Checks (CI)

Tests that run by themselves (CI, continuous integration) on each [pull request](#pull-request-pr): green if they pass, red if not.

**Why it matters to you:** red means something is broken: don't [merge](#merge) yet.

### Merge

Bringing a [pull request](#pull-request-pr)'s changes into [`main`](#main): ask Claude "is #12 ready to merge?" for "Ready" or "Not yet" and why; nothing merges until you choose "Merge it now".

**Why it matters to you:** once merged, the change is part of your project.

### Merge queue

GitHub [merging](#merge) [pull requests](#pull-request-pr) in turn, each tested with [`main`](#main) and those ahead.

**Why it matters to you:** a green pull request never goes stale as `main` moves.

### Revert

Undoing a [merged](#merge) change with a new [pull request](#pull-request-pr): ask Claude to revert it.

**Why it matters to you:** a mistake is never final.

### Preview link

A [pull request](#pull-request-pr)'s link to a working copy of the change, to try before you [merge](#merge). "Add try-it links" turns them on.

**Why it matters to you:** you see the change, not only its code.

### Cloud session

Claude Code on Anthropic's computers, via the Claude app or claude.ai/code.

**Why it matters to you:** nothing to install.

## The kit's words

### Guided start

How a session begins: Claude asks "What are we working on?" with choices; type `/start` any time.

**Why it matters to you:** you never need to recall a command.

### Experience level

*New to building* or *Developer*; say "explain less" or "explain more" to change it.

**Why it matters to you:** it changes how much Claude explains, never what's allowed.

### Ticket

One small piece of work as a GitHub issue: what to build and how to tell it's done.

**Why it matters to you:** each is built in its own session and [pull request](#pull-request-pr).

### Spec

A bigger feature written down with its decisions and tests, then split into [tickets](#ticket).

**Why it matters to you:** you agree what gets built first.

### Decided for you

What Claude settled while planning, with reasons, in a [spec](#spec) or [ticket](#ticket).

**Why it matters to you:** you're asked only what's yours; object to any line.

### The batch

Questions only you can answer on a [spec](#spec) draft, asked together, once.

**Why it matters to you:** you answer in one sitting.

### Map

A plan for work too big for one [spec](#spec), decided one question at a time.

**Why it matters to you:** a big idea is settled in steps.

### Study

Research before building: agents gather evidence and play made-up people, ending in build it, prototype first, or stop.

**Why it matters to you:** you learn if it's worth building first.

### Review panel

Claude reviewers who each read a change, a [spec](#spec) or a [map](#map) decision from one side, round after round. The small review is one round of Correctness for a [ticket](#ticket) marked small; the light review, asked for, is one round with no walk-through of the screens, never chosen for you.

**Why it matters to you:** mistakes are caught before you see the change.

### Bar

Where a [ticket](#ticket)'s review stops: what it must handle, its safe fallback when unsure, and the limits it accepts.

**Why it matters to you:** reviews end at what you asked for.

### Safety rules

What your project must not break: rules under a heading like "Safety rules", and the sensitive data and secrets its [profile](#profile) lists in `profile.md`.

**Why it matters to you:** reviews hold plans to them; rules listed elsewhere aren't safety rules.

### Known defects

One issue listing, a comment each, lesser problems reviews find outside a change; only those above the floor (a security or safety problem, lost or exposed data, a broken test or [check](#checks-ci)) get a [ticket](#ticket).

**Why it matters to you:** small problems are listed, not piled up as tickets.

### Architecture

Your code's layout, in `docs/architecture/`: an overview of shared rules, a page per part, and the pages list, built by the kit, of their interfaces and helpers.

**Why it matters to you:** each [review panel](#review-panel) reads the pages a change touches, so new code follows your rules.

### Solo mode

A project before GitHub protects [`main`](#main): the kit refuses Claude's changes straight to `main`.

**Why it matters to you:** Claude's changes reach `main` only when you [merge](#merge).

### Protect `main`

GitHub's rules (a ruleset), ending [solo mode](#solo-mode): every change to [`main`](#main) goes through a [pull request](#pull-request-pr); "Require these checks" stops a [merge](#merge) while [checks](#checks-ci) fail.

**Why it matters to you:** GitHub itself then stops mistakes reaching `main`.

### Unattended run

Claude building ready [tickets](#ticket) while you're away, each in a [cloud session](#cloud-session).

**Why it matters to you:** work goes on; you come back to a report.

### Conductor

The session running an [unattended run](#unattended-run): it hands out [tickets](#ticket) and reports.

**Why it matters to you:** you talk to it about a run.

### Profile

Your project's kit settings in `.claude/workflow/profile.toml`, like its test commands.

**Why it matters to you:** Claude reads it instead of guessing.

### Check the set-up

Ask Claude to "check the set-up" for what's missing, each with its fix.

**Why it matters to you:** you see what's left to set up.
