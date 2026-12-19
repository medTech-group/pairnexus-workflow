---
name: update-workflow
description: Update a project's vendored copy of the pairnexus workflow kit (and its Matt Pocock skills) to a newer release, keeping the project's own edits, through a reviewed pull request.
disable-model-invocation: true
---

# Update the vendored kit

This runs from a checkout of the new kit release (`KIT`), with `WF` as `python3 $KIT/scripts/workflow.py`.

**The kit's home** (`<kit repo>` below) is what `python3 .claude/workflow/bin/workflow.py version --repo` prints: the repository the project's copy came from, a fork's own. A copy older than 0.1.7 can't say: there it is the upstream, `medTech-group/pairnexus-workflow` (or your fork, if the project was set up from one). **Moving a project to a fork:** `<kit repo>` is the fork, whatever the project's copy prints; the update brings the fork's `KIT_REPO`, which the project follows from then on.

**The release, never `main` between releases.** The latest is what `python3 .claude/workflow/bin/workflow.py version --fresh` names. A project on a kit older than 0.1.5 has no `version` command: there, `git ls-remote --tags --refs https://github.com/<kit repo> 'v*' | sed 's#.*/v##' | sort -V | tail -1`. Clone that release outside the project, so nothing of it is committed by mistake:

```bash
KIT=$(mktemp -d)/pairnexus-workflow && git clone --depth 1 --branch v<version> https://github.com/<kit repo> "$KIT"
```

Then follow **this release's** copy of this skill, `$KIT/skills/update-workflow/SKILL.md`, not the project's older one.

1. **Where it stands.** In the project, run `python3 .claude/workflow/bin/workflow.py vendor verify`. It reports:
   - the kit's version;
   - files missing or changed since they were vendored;
   - whether the hooks are in place, and whether the guard's entry differs from the kit's;
   - whether the plugin is also enabled.
2. **The new release.** Read `$KIT/CHANGELOG.md` from the current version up. Note anything that needs a profile change, and any "For projects updating" step (a change to the project's `CLAUDE.md`, say).
3. **Matt Pocock's skills.** Check them out at the SHA the new release pins, in `$KIT/.claude-plugin/marketplace.json`.
4. **The update.** On a branch in the project:

   ```bash
   WF vendor update --project <project> --mattpocock <that checkout>
   ```

   `--mattpocock` is required whenever the lock records Matt Pocock's skills. Without it they would be dropped, and the update refuses.

   For each file:
   - **unchanged in the project:** replaced with the kit's new version;
   - **changed in the project, unchanged in the kit:** the project's edit is kept, and listed under `kept`;
   - **changed in both:** the project's version is kept, the kit's is written beside it as `<file>.new`, and it is listed under `conflicts`;
   - **dropped by the kit but changed in the project:** kept, and recorded as orphaned.

   List the `kept` files in the PR body, so the owner sees which of the project's own edits carry on.
5. **Each conflict:**
   1. merge the two versions by hand, keeping the project's intent;
   2. run `WF vendor resolve <file>`, which records the merged file in the lock and deletes the `.new` file;
   3. explain the merge in the PR body.
6. **Check it.**
   - Run `WF profile check` and `WF vendor verify --strict`.
   - Make the changelog's profile changes, and its "For projects updating" steps.
   - **The weekly update check:** if `.github/workflows/workflow-kit-update.yml` is missing, copy it from `$KIT/templates/github/workflow-kit-update.yml`. It opens an issue when a newer release is out.
   - **The "Workflow" section in `CLAUDE.md`:** if it lacks set-up's line (step 8) that Claude says so and offers to split or simplify a command the guard's hook timed out on, add it, keeping the rest of the section as it is.
   - **The files set-up copied once,** which `vendor update` doesn't track: compare each with the new release's template and bring over what changed (except where an item says otherwise), keeping the project's own edits (the base branch name in `workflow-kit.yml`, for instance). Show each change in the PR body.
     - `.github/workflows/workflow-kit.yml` with `$KIT/templates/github/workflow-kit.yml`;
     - `.github/workflows/workflow-kit-update.yml` with `$KIT/templates/github/workflow-kit-update.yml`;
     - `docs/agents/issue-tracker.md` with `$KIT/templates/issue-tracker.md`;
     - `.github/ISSUE_TEMPLATE/build-ticket.md` and `owner-task.md` with `$KIT/templates/github/ISSUE_TEMPLATE/`;
     - `.github/pull_request_template.md`, only in the update that brings it in (the changelog's "For projects updating" line for it). Run the new release's `WF pr-template` as set-up's step 11 does, in the project: `--existing <project>/<file>` when it has a template of its own, printed to `<project>/.workflow/pr-template.md` and moved into place only when it exits 0. The result is shown in the PR body: the template added, or the "In plain words" headings at the top of the project's own. One that starts with them already is left as it is. After that update the file is the owner's: later updates leave it as it is, even when the owner has changed the headings.
7. **The architecture overview.** In the update that brings it in (the changelog's "For projects updating" line for it, from the project's version up), the update does what set-up does (its step 3, item 1, "The architecture overview"): it writes `docs/architecture/README.md` from `$KIT/templates/architecture-overview.md` and adds `"docs/architecture/README.md"` to `project.rules`, after the project's own rule documents. When `project.rules` lists it already (an entry naming `docs/architecture/README.md`, a `#heading` after it and a leading `./` ignored), nothing is moved or written. Otherwise, in this order:
   - **An existing `docs/architecture/README.md`** is the project's own: move it (`git mv`) to `docs/architecture/earlier-overview.md` first, only when `project.rules` doesn't list it yet. An existing `earlier-overview.md` is never overwritten: the moved file takes the next free name, `earlier-overview-2.md`, then `earlier-overview-3.md`, and so on. Other files in `docs/architecture/` stay as they are.
   - Then write the overview from the template as it is, list it, and run `WF profile check` again.

   Show both in the PR body. Later updates leave it alone: the overview is the project's from then on, so they never compare it with the template, even when the kit's template changes, and it isn't among the files set-up copied once (step 6).
8. **The project's experience default.** When `WF profile check` shows `"experience": null` (the profile has no `experience`), ask once, with `AskUserQuestion`: "How much do the people working on this project know, as its default?" Each person's own answer still wins over it. When they gave their own level earlier in this session, put that level first, "(Recommended)", and say this one is the project's default, not theirs again. The options:
   - *new to building*: "Explain the words and go one step at a time.";
   - *developer*: "Keep it short: git, pull requests and CI are familiar.";
   - *Leave it unset*: "The guided start asks each person instead."

   Write the answer in the profile's `[project]` table, on a line of its own: `experience = "new"` or `experience = "developer"`, in place of a commented `# experience = …` line if there is one. Run `WF profile check` again. It goes in the same pull request as the update, so it costs no pull request of its own. A skipped question or *Leave it unset* writes nothing: this update doesn't ask again, and each later update asks once while the profile has no `experience`. The level changes only how the kit words things and paces itself in a conversation: what it writes on GitHub (this PR's body included) is the same for every level, plain summary first.
9. **Who writes code.** When `WF profile check` shows `"code_writers": null` (the profile has no `code_writers`), first look for an open pull request changing `code_writers` in the profile (from `workflow/code-writers`, or any other, an earlier kit update's among them). If there is one, ask nothing: name it in this pull request's body, since two answers could merge into a profile with two `code_writers` lines. Otherwise ask it a single time, with `AskUserQuestion`, after the update's other files are written (from the moment the profile says `"ticket"`, this session writes no code): "Who writes code in this project?" The options:
   - **Only ticket sessions (Recommended)**;
   - **Any session**;
   - **Not now**: "Nothing changes, and checking the set-up offers it again."

   Word the two answers, and what "only ticket sessions" means while the profile names no ticket environment (`run.ticket_environment` empty), in set-up's words ("Who writes code" in `$KIT/skills/setup-workflow/SKILL.md`). With **Only ticket sessions**, propose `code_paths` as set-up does ("The code paths"), for the owner to confirm. Write the answer in the profile's `[guard]` table as set-up does: a plain `code_writers = "ticket"` or `code_writers = "any"` line on its own, and `code_paths`, each in place of its line there, or of a commented one, or at the end of `[guard]` when neither is there. Run `WF profile check` again. It goes in the same pull request as the update. A skipped question or **Not now** writes nothing, as the experience question's does: this update doesn't ask again, each later update asks once while the profile has no `code_writers`, and doctor and "check the set-up" go on offering "Choose who writes code".
10. **The PR,** titled "Update the workflow kit to <version>" (so the guided start sees it's open and doesn't offer a second). Commit, then push the branch in a command of its own, never chained with the commit (`git commit … && git push`), which the guard refuses under `code_writers = "ticket"`. It gives the version change, the changelog's highlights, the architecture overview written and listed (in the update that brings it in, with the name an existing `docs/architecture/README.md` was moved to), the experience default written (if any), who writes code (if answered; with only ticket sessions and no ticket environment, that nothing writes code until one exists, and "Set up unattended runs" makes one) and the conflicts resolved, and, when `.claude/settings.json` changed, that the guard's hook entry was rewritten and why (since #57: `"onFailure": "block"` and a 30-second timeout, so a guard that times out or can't start blocks the tool; the project's own hooks are kept), so the owner reviews it like any other change, and closes the open "Workflow kit update:" issue, if any (`Closes #<n>`). It touches protected paths, so it's the owner's to review and merge.
