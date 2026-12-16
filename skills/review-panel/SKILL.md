---
name: review-panel
description: Review a diff or pull request with independent agents in parallel - Standards, Spec, Correctness (with a security review where it applies) and, for UI, API or CLI changes, an explorer that uses the change from outside. Also the planning review of a map decision's or a spec session's ADRs and glossary (and a spec session's architecture lines), or a spec's draft, before it's offered or published, and the research check and the look on a research pull request (notes under docs/research/). Use on any branch or PR, inside build-ticket or alone.
---

# The review panel

Independent reviewers read the change fresh, each in its own context and in parallel. They report; they change no code. You verify each finding and fix the real ones (under the rule for build reviewers, a fresh fixer makes the fixes: section 3).

`WF` is the kit's CLI: `python3 .claude/workflow/bin/workflow.py` (vendored), or `python3 <this skill's directory>/../../scripts/workflow.py` (plugin).

## 1. Gather the inputs, outside the repo

Make a scratch directory outside the repo, for example `/tmp/review-<ticket>-r<round>/`. Write into it:

- `commit.txt`: `git rev-parse HEAD`, the commit this round covers.
- `diff.patch`: `git diff <base>...HEAD`. The base is the pull request's base branch (the profile's `project.base_branch` unless it targets another), as `origin/<base>` after a `git fetch`.
- `ticket.md`: the ticket's body and comments, its spec (the issue under "Parent") and the issues they link.
- `rules.md`: the project's rules, copied from each document in the profile's `project.rules` (safety rules, wording), plus `profile.md`'s sensitive-data and secrets sections.
- **The architecture pages:** each page `WF index reads --base origin/<base>` prints (a page with no `Covers:` line among them), copied beside `rules.md`, each at its path in the project (`docs/architecture/orders.md` becomes `<scratch>/docs/architecture/orders.md`). The overview (`docs/architecture/README.md`, printed first) reaches them once, through `rules.md`: leave it out of the copy when `project.rules` lists it, and copy it with the pages when it doesn't. From the repository's root, when `project.rules` lists the overview:

  ```
  WF index reads --base origin/<base> > <scratch>/reads.txt && grep -vxF docs/architecture/README.md <scratch>/reads.txt | while IFS= read -r f; do mkdir -p "<scratch>/$(dirname "$f")" && cp "$f" "<scratch>/$f"; done
  ```

  When it doesn't:

  ```
  WF index reads --base origin/<base> > <scratch>/reads.txt && while IFS= read -r f; do mkdir -p "<scratch>/$(dirname "$f")" && cp "$f" "<scratch>/$f"; done < <scratch>/reads.txt
  ```

  With no `docs/architecture/` folder it prints nothing, and there is nothing to copy. If it exits non-zero, it says why (a base it can't find, or no merge base in a shallow clone): fetch the base and run it again, and never start the reviewers without the pages it names.
- `pages.md`: `WF index pages`'s output, every page's file, `Covers:`, interface and helpers, so each change sees every interface and every shared helper.
- `run.md`, in a ticket session:
  - the ticket's area, from its `Area:` line, with that area's globs from the profile's `[areas]`;
  - the briefing's "Running alongside you" section, as written;
  - the profile's `guard.protected_paths`;
  - and this line: "`docs/architecture/` is never another area's files: lines there are always the change's own, whatever an area's globs match."
- `previous.md`, from round 2: the earlier findings and what was done about each.

The overview in `rules.md` and the pages copied under `docs/architecture/` are the architecture documents given. `pages.md` and `run.md` are inputs beside them, not among them.

**Under the rule for build reviewers** (section 10), add these, `<scratch>` being this review's scratch directory:

- `rule.md`: section 10, copied as it is, with:

  ```
  sed -n '/^## 10\. The rule for build reviewers$/,$p' <this skill's directory>/SKILL.md > <scratch>/rule.md && test -s <scratch>/rule.md
  ```

  If it fails, stop and find out why: never start the reviewers with an empty or missing `rule.md`.
- `bar.md`: the ticket's `## Bar`, or the bar its spec gives for its tickets, as written; "None" when neither gives one.
- `previous.md`, from the second review (round or pass), in place of the one above:
  - each earlier review (its kind, number and commit) with its findings numbered as in its record, each with its mark, its part exactly as the reviewer wrote it, its severity and what was done: fixed in which commit with which test, a ticket to fix it filed as which issue, contested with the written reason, or ruled kept or overturned;
  - under "Contests to rule on", the last review's contested findings, each with its number, its reason, and what it needs to be re-entered if kept: its reproducer, its part, and its `security` and area if it has them;
  - the parts that took the bar's fail-closed form or were split out;
  - under "Moved criteria", each acceptance criterion moved by a split, quoted, with the ticket it moved to;
  - under "Failures", each failure step 5 of section 3 found after the last fixer, with the command that shows it and its output.
- `since.patch`, from the second review: the pull request's own changes since the last review, round or pass, with the base branch's changes left out. `<last>` is the commit the last review covered. Before the pull request opens, it is in that review's `commit.txt`. After, it is the `commit=` of the latest review record that `merge-check` counts: one posted from an account with write access. After a `git fetch`:

  ```
  old=$(git merge-base origin/<base> <last>)
  new=$(git merge-base origin/<base> HEAD)
  tree=$(git merge-tree --write-tree --merge-base="$old" "$new" <last>) && git diff "$tree" HEAD > <scratch>/since.patch
  ```

  It replays the reviewed change onto the base the head is on, and compares that with the head. If it fails (the reviewed change conflicts with the base merged in since, the commit can't be found, or git is older than 2.40), write no `since.patch`: with none, the reviewers treat the whole change as new.

The reviewers read these files. The Correctness reviewer can't run git or reach GitHub.

## 2. Start the reviewers (one message, all at once)

**Standards and Spec.** Load Matt Pocock's `code-review` skill with the Skill tool (`code-review`, or `mattpocock-skills:code-review` as a plugin). Build its two sub-agent prompts as its own steps say, with the base above as the fixed point and `ticket.md` as the spec, so it never needs to ask. Start both with the Agent tool.

**Correctness.** The `correctness-reviewer` agent (`pairnexus-workflow:correctness-reviewer` as a plugin). Give it:
- the scratch directory's path;
- the list of changed files, to read in full in the repo;
- the round number.

For an auth, upload, payment or API change, also run the security review: run it in an agent of its own, told to use the `security-review` skill on the branch, so its prompt gets the architecture's line (below).

**The architecture.** Add these lines to the prompts you write, `<scratch>` filled in. Standards:

```
The architecture documents given are in <scratch>: the overview in rules.md and the pages copied under docs/architecture/. Beside them, pages.md lists every page's interface and helpers (and run.md, in a ticket session, names the ticket's area, what runs alongside it and the protected paths). For each new function, check or constant in the change, search the codebase for existing logic that does the same, and report each copy you find, with where the existing logic is. Check the change against the architecture documents given: their rules are written rules, like those in rules.md.
```

Spec and security:

```
Check the change against the architecture documents given in <scratch>: the overview in rules.md and the pages copied under docs/architecture/. Their rules are written rules, like those in rules.md. Beside them, pages.md lists every page's interface and helpers.
```

The Correctness reviewer's own file names them; the explorer doesn't get them.

**Explorer.** The `ui-explorer` agent, when the explorer isn't `none` (the briefing's UI explorer in a ticket session, else the profile's `ui.explorer`) and the change touches a screen, an endpoint or a command. Give it:
- the profile's `[ui]` settings;
- `ticket.md`;
- the screens, endpoints or commands the change touches;
- the scratch directory for its own files.

Tell the Correctness reviewer and the explorer to try risky commands (pushes, `gh` writes, guard experiments) only in a throwaway copy whose `origin` is a local bare repository, and to write test inputs with file tools rather than shell heredocs.

Tell the explorer, too, that a command under review that writes files (`workflow adopt`, `workflow vendor`, `workflow repair`, the set-up step that saves `workflow pr-template`'s output, anything taking `--project` or `--out`, and any other command that writes files, `workflow evidence` among them) runs only against an absolute path to a scratch project, never the session's checkout: a fresh temporary directory, or a `git clone` of the checkout into one with its `origin` removed, never a `git worktree`, which shares the session's `.git`. It gives `--project` the scratch project's absolute path on every call: left out (or empty, for `vendor`), the flag means `$CLAUDE_PROJECT_DIR` or the nearest checkout. It runs `git status --porcelain --ignored --untracked-files=all` in the session's checkout (and in the clean copy too, when it has one) before and after, and reports any difference between the two as a finding. It never tries to undo a change: the guard can refuse the undo, and you decide what to discard (section 3). Its own text says how to run a command that has no `--project`.

Give each reviewer the round number. From round 2, give each `previous.md`, so it checks the fixes and doesn't repeat itself.

**Under the rule** (section 10), every reviewer follows `rule.md`. Open each prompt you write with this line, `<scratch>` filled in: the two prompts for `code-review`'s Standards and Spec reviewers, and the security review's (run it in an agent of its own, told to use the `security-review` skill on the branch):

```
Follow the rule in <scratch>/rule.md: it says how to mark and report each finding.
```

`correctness-reviewer` and `ui-explorer` read it themselves: give each the scratch directory (the explorer as well as its own files' directory), and they follow its `rule.md`.

## 3. After each round

1. Check each finding against the code. A reviewer can be wrong.
2. Fix every real one, with a test for each bug. Under the rule (section 10), a fresh fixer makes them instead, in the order **The fixer** (below) gives, and a finding marked a ticket to fix it or a note isn't fixed here (the paragraph after these steps).
3. Record each that isn't a problem, with the reason. Under the rule, a blocking finding's reason is the fixer's (**The fix rule**).
4. Run `git status`: it must show nothing a reviewer made. Discard anything stray and say so. If the guard refuses the discard (a protected file), finish in a clean copy, and say so in the PR body: `git worktree add --detach <a directory outside the repo> HEAD`, commit there, and push with `git push origin HEAD:<branch>`. Do everything after it there: later fixes, the tests, `commit.txt`, the diff and the next rounds. Give the reviewers the clean copy's absolute path as the repo: the explorer runs the CLI from it, and checks both it and the session's checkout with `git status`.
5. Rerun the typecheck and the affected tests. Under the rule, you fix nothing yourself: a failure goes in the findings table and under "Failures" in the next review's `previous.md`, whose Correctness reviewer reports it as a finding (section 10), so that review's fixer gets it.
6. Post the round's review record (section 4).

A record under the rule (section 10), written with `--findings` (section 4), comes from the reviewers' reports: every finding a reviewer reported goes in the findings file as reported, even one you judge not a problem. Such a finding marked blocks is contested only when the fixer contests it (**The fix rule**), never by you: its reason, the fixer's, goes in the findings table and in the next review's `previous.md`, under "Contests to rule on", and the next review rules on it. One marked a ticket to fix it is never dropped: it is filed as the reviewer marked it, the way `build-ticket` files tickets to fix findings, and your doubt goes in the findings table. The one exception is a security problem the change adds (`security: change`) marked a ticket to fix it: it is never filed, but fixed in the pull request, since it still blocks (section 10). Its entry keeps the reviewer's floor `security` and has no `issue`, and its review is not clean. A note is answered with its reason in the findings table. Neither is ruled on. A finding flagged kept after a contest is never contested again: it is fixed. One entry for each finding each reviewer reported. A mark is the reviewer's: copy it, its part, its reproducer, its floor and its flags (`known` among them) as written, and never change one.

**The fixer.** Under the rule (section 10), each review's fixes, round 1's included, go to a fresh `fixer` agent (`pairnexus-workflow:fixer` as a plugin), never one kept from an earlier review, and you make none yourself: you build the change, start the reviewers and the fixers, post the records and keep short summaries. A finding you doubt goes to the fixer all the same: it checks it, and your doubt goes only in the findings table. The order, after each review:
1. the findings file written, and its tickets filed (`build-ticket`);
2. step 4;
3. the record posted (step 6), and, once the pull request is open, `WF merge-check` run on the head, since it says `mechanism_repeats` only while the head is the latest record's commit;
4. the fixer, when there is anything to fix, with `part.md` from that answer, a split's ticket filed first (`build-ticket`);
5. step 5, on the head it pushed.

A finding the fixer reports refused by the guard stops the ticket, whatever the refusal: one of the never-list, or a hook that timed out again after its one split. Never work around it: stop as `build-ticket` §5's "Still red after three fix attempts" says, the refusal as the reason, naming only a security finding's area, with its details (the refusal's message included) given to the owner privately, as `build-ticket` §3 says for `security: main`. A refused finding never waits for a later review, which could pass over it.

Give it the repository's path (the clean copy's, after a step 4 that made one), the branch's name, and a scratch directory of its own, `/tmp/fix-<ticket>-<review>/` (`<review>` being `r<n>` or `pass<k>`, as the review's own), holding only these, and nothing of this session's history (no `previous.md`, no summaries):
- `ticket.md`, `bar.md` and `rules.md`, copied from the review's scratch directory;
- `findings.md`: the findings to fix, numbered as in the review's findings file. Each comes with its part, where it is, its reproducer, the reviewer's one-line fix, and its `security` and area; one kept after a contest comes with the ruling and its reason. They are the review's findings marked blocks, and any security problem the change adds (`security: change`) marked a ticket to fix it. An overturned one isn't given to it: it counts for nothing. A blocking security or safety problem in code on the base branch (`security: main`) goes in only in attended work: in a run it holds the ticket for the owner (`build-ticket`), and the fixer never sees it;
- `moved.md`: the criteria moved by a split, quoted, each with its ticket, or "None";
- `head.txt`: `git rev-parse HEAD`, the head it starts from;
- `part.md`, when `merge-check` says to give a part the safe fallback or split it out: each such part's name exactly as the records give it, and which for each.

If auto-merge is armed, disarm it first: the fixer pushes. Its report gives each finding's outcome: the commit and the test for each fixed one (they go in the findings table), the reason for each contested one, the part for each taken with its part, and the guard's refusal for each refused.

**The fix rule.** The `fixer` agent follows it, and gives it in full. For each finding it is given:
- Check it against the code first: a reviewer can be wrong.
- A defect: its reproducer as a failing test first, then the fix that makes it pass. A missing test (an acceptance criterion unmet, or behaviour untested): the test is the fix.
- Narrow first: prefer a fix that removes a case, refuses more or deletes text over one that adds; a defect it can't fix in place, it fixes by refusing the case it fails on. A fix that adds an exception, a state or a rule tests both sides of it in the same commit.
- Change nothing a finding doesn't need, never build a moved criterion, and never put back a part split out.
- Then the typecheck and the affected tests, a commit for each finding, a push, and each finding's outcome reported.
- "Not a problem": the finding is contested with a written reason, never fixed silently or dropped; its reason is the contest's, in the findings table and under "Contests to rule on". A finding kept after a contest is fixed, never contested again; one overturned counts for nothing. Every finding ends fixed, contested, taken with its part (a part in `part.md`, replaced or taken out) or refused by the guard. A security finding is never taken with its part, and a security problem the change adds marked a ticket to fix it is fixed, never contested: it still blocks (when its reproducer already gives the right result, the test is the fix). The fixer never changes a mark.
- A security problem the change adds: its test's name, its row in the findings table and its commit message name only its area, and so does every other word the fixer writes in the repository.

## 4. Post the review record

Post a record on the pull request after every round, whatever it found, and after each later Correctness pass, in attended and unattended sessions alike. A record says which commit was reviewed, by whom, and whether anything was left to fix, so a merge never has to guess.

- **A round:** with the commit from `commit.txt` (the branch's head when the round ran, from `git rev-parse HEAD`), the reviewers that ran (from `standards`, `spec`, `correctness`, `security`, `explorer`), and `--clean` when the round found nothing to fix, else `--not-clean`:

  ```
  WF review-record --kind round --round <n> --commit <sha> --reviewers standards,spec,correctness --clean > /tmp/review-<ticket>-r<n>/record.md
  ```
- **A later Correctness pass:** the round it follows, the commit from its own `commit.txt` (section 5), only `correctness`, and `--clean`, or `--not-clean` when it found something to fix:

  ```
  WF review-record --kind pass --round <last round> --commit <sha> --reviewers correctness --clean > /tmp/review-<ticket>-pass<k>/record.md
  ```
- **Under the rule** (section 10), a round's or a pass's record is written from its findings file, `findings.json` in its scratch directory, with `--findings` in place of `--clean` or `--not-clean`: its result is worked out from the marks, not clean when any finding blocks: one marked `blocks`, or a security problem the change adds (`security: change`) marked a ticket to fix it.

  ```
  WF review-record --kind round --round <n> --commit <sha> --reviewers standards,spec,correctness --findings /tmp/review-<ticket>-r<n>/findings.json > /tmp/review-<ticket>-r<n>/record.md
  WF review-record --kind pass --round <last round> --commit <sha> --reviewers correctness --findings /tmp/review-<ticket>-pass<k>/findings.json > /tmp/review-<ticket>-pass<k>/record.md
  ```

  The file is a JSON object, always, so no outcome or split flag is ever lost: `findings`, the list, empty when no reviewer reported anything; `outcomes`; and `split`. Each finding (section 3) gives its `mark` (`blocks`, `ticket` or `note`), its part as `mechanism`, its `reproducer` (needed for `blocks`, and never shown in the record), `covered` (the bar's fail-closed form covers it), `contested` (a finding of the last review kept after a contest, re-entered here), `security` (`change` or `main`) with its `area`, `issue` once its ticket is filed, `floor` on a finding marked `ticket` (`security`, `safety`, `data`, `test`, `reuse` or `late`: section 10, **The floor**; `data` and `test` need a `reproducer`; `security` needs `security: main` or `security: change` with its `area`, and `safety` needs `security: main` with its `area`; a `ticket` with `security: change` has a `reproducer` and no `issue`, and makes the result not clean), and `known` (true on a note below the floor, for "Known defects"). `floor`, `known` and `reproducer` stay in the file: the record never shows them. `outcomes` gives what became of the last review's findings after its record was posted (each contest's ruling, a part that took the bar's fail-closed form, a part split out to a ticket), and `split` is true when the ticket was itself made by a split. For example:

  ```
  {
    "findings": [
      {"mark": "blocks", "mechanism": "the requeue order", "reproducer": "a dropped PR requeued twice: queued once", "covered": true},
      {"mark": "ticket", "mechanism": "label sync", "floor": "reuse", "issue": 415},
      {"mark": "note", "mechanism": "wording", "known": true}
    ],
    "outcomes": [
      {"outcome": "contested", "finding": 2, "ruling": "overturned"},
      {"outcome": "fail-closed", "mechanism": "the merge gate"},
      {"outcome": "split", "mechanism": "the preview reader", "issue": 416}
    ],
    "split": false
  }
  ```

A round's or a pass's record also names two hashes of the pull request's own changes at that commit, `diff=` (with their context lines) and `lines=` (the changed lines alone), which the command computes from the diff against the merge base of `origin/<base>`, fetched first. When the pull request's base branch isn't the profile's `project.base_branch`, add `--base <branch>` to the command. A hash it can't compute reads `unknown`, and it says why on standard error: the record still counts, and `record.md` holds only the record.

Keep `record.md` only when the command exited 0. If it refuses, delete the empty `record.md`, fix what it names and run it again: never write a record by hand.

Post `record.md` as it is, as a comment on the pull request: `gh api repos/<repo>/issues/<pr>/comments -F body=@/tmp/review-<ticket>-r<n>/record.md` (the pass's path for a pass), or the GitHub MCP tools with its text. It already ends with the agents' marker; add nothing.

No pull request yet (the first rounds of `build-ticket` run before it opens)? Keep each `record.md` in its scratch directory and post them, oldest first, as soon as the pull request is open.

## 5. When to stop

Repeat on the new diff until a round finds nothing to fix, at most the briefing's review rounds in a ticket session, else the profile's `run.review_rounds` (a ticket that gets the small review has its one round: section 7). For a light review, or when the briefing's review rounds are 1, follow the light review (section 6) instead, unless the ticket gets the small review (section 7).

- Anything still open after the last round goes to the owner in the PR body, never silently; under the rule (section 10), Correctness passes carry it on until one is clean instead.
- Any commit after the last round gets a Correctness pass on just those commits before merging, except a merge of the base that leaves the pull request's own changes identical, which needs CI only: after pushing a merge of the base, run `workflow merge-check` (`--fetch <PR> --json`, in a ticket session with the briefing's flags) and run a pass only when it asks for one. Before a pass starts, `mkdir -p /tmp/review-<ticket>-pass<k>` (its scratch directory, `k` counting the passes from 1) and write `git rev-parse HEAD` to `commit.txt` there: the commit it covers, never one made after. Then post its record (section 4). Under the rule (section 10), a pass reviews the changes since the last review, round or pass (`since.patch`, section 1), not since the last round.
- **Passes stop at the pass cap:** at most the briefing's pass cap in a ticket session, else the profile's `run.review_passes`, counting every pass after the last round, each record once, on any commit, except a pass on a merge of the base after a clean review that left the pull request's changed lines as they were, which `merge-check` asks for even at the cap (a pass that rechecks open findings always counts). When one more pass would be needed past it, `workflow merge-check` says `passes_used_up`: run no further pass. What's still open goes to the owner in the PR body, and the owner decides (in attended work they can choose "One more pass").
- **The pass cap `until-clean`** (a briefing's or the profile's, #402) is no cap: after the last round, fix each pass's findings and run another, until one is clean. `merge-check` never says `passes_used_up`. Keep the PR body's findings table current after each pass: in a run, the end time can come first, and the conductor then sets the ticket aside with its open findings there.
- **Under the rule** (section 10), there is no pass cap, in runs and attended work alike, whatever the briefing or the profile says: after the last round, a fresh fixer fixes each pass's findings (section 3) and another pass runs, until one is clean; `merge-check` never says `passes_used_up` for its records. Nothing still open goes to the owner: in a run the end time is the only limit, and in attended work the session stops after 10 reviews that weren't clean in one session, leaving a hand-off to carry on from (`build-ticket`).

## 6. The light review

A shorter review for a low-risk change, asked for as "build #12 with a light review" (`build-ticket`, "Review it"). It keeps every reviewer but the explorer, and it never changes the merge rule (flow §4): CI green, the review record, the owner's review of kit and CI files and the rest of it all stand.

- **Round 1** runs the full panel (Standards, Spec, Correctness, and the security review where it applies) but no UI explorer. Its record:

  ```
  WF review-record --kind round --round 1 --commit <sha> --reviewers standards,spec,correctness --clean > /tmp/review-<ticket>-r1/record.md
  ```

  (`standards,spec,correctness,security` when the security review ran; `--not-clean` when it found something to fix; under the rule, `--findings` in place of `--clean` or `--not-clean`, as section 4 says.)
- **If round 1 isn't clean,** fix its findings as in section 3, then run Correctness-only rounds until one is clean, at most 2 more. Each is a round of its own, with its own scratch directory, `commit.txt` and `previous.md`, and posts its record as a round, never as a pass:

  ```
  WF review-record --kind round --round <n> --commit <sha> --reviewers correctness --clean > /tmp/review-<ticket>-r<n>/record.md
  ```

  (`--not-clean` when it found something to fix; under the rule, `--findings`, as section 4 says.) The 2 is fixed, whatever `run.review_rounds` says: with the briefing's review rounds at 1, these rounds come on top of its "at most 1".
- **Post each record** as section 4 says. A later commit after the last round still gets its Correctness pass (section 5).
- **Anything still open** after them goes to the owner in the PR body, never silently. Under the rule (section 10), nothing does: Correctness passes follow until one is clean (section 5), with no hand-off to the owner.

**In a run:** when the briefing's review rounds are 1, ticket sessions use this same shape, except on a ticket that gets the small review (section 7), so one round means one full-panel round, without the explorer, in attended and unattended work alike. There the owner chose it, by giving the run one review round; it is never chosen for the person.

## 7. The small review

The review of a ticket marked `Review: small` while its diff stays within the small threshold: at most the briefing's small threshold in a ticket session, else the profile's `run.small_max_lines` changed lines in `run.small_max_files` files, both outside tests (`build-ticket`, "Review it", measures it first). Planning writes the mark (flow §2). Like the light review, it never changes the merge rule (flow §4): `workflow merge-check` holds a review with no Spec round to the threshold.

- **One round.** Its reviewers, started as section 2 says:
  - Correctness;
  - the security review, where it applies (section 2);
  - the explorer, only where it would run in any round: the explorer isn't `none` and the change touches a screen, an endpoint or a command.

  No Standards and no Spec reviewer. The inputs are section 1's.
- **Its record** is an ordinary round record, as section 4 says, with the reviewers that ran:

  ```
  WF review-record --kind round --round 1 --commit <sha> --reviewers correctness --clean > /tmp/review-<ticket>-r1/record.md
  ```

  (`correctness,security`, `correctness,explorer` or `correctness,security,explorer` when those ran; `--not-clean` when it found something to fix; under the rule, `--findings` in place of `--clean` or `--not-clean`, as section 4 says.)
- **Fixes after it** are covered by Correctness passes (section 5), under the pass cap (under the rule, there is none: section 5). There are no further rounds: when the round isn't clean, fix its findings as in section 3, and a clean pass on the head lifts them.
- **Past the small threshold,** measured before reviewing or as `merge-check`'s `past_small_threshold`, the ticket doesn't get the small review: run the full panel (section 5), or the light review (section 6) in a 1-round run. The pull request's body says the diff overruled the mark. After a small round already ran, that is one full-panel round (the light review's round 1 in a 1-round run, without the explorer) with the next round number, allowed past the round limit; if it isn't clean, fix its findings and run a Correctness pass, with no further round.
- **Anything still open** after the pass cap (or, with `until-clean`, at the run's end time) goes to the owner in the PR body, never silently. Under the rule (section 10), nothing does: Correctness passes follow until one is clean (section 5), with no hand-off to the owner.

## 8. The planning review

Planning is reviewed before it's offered or published (flow §1 and §2): a map decision's pull request (its ADRs and glossary), a spec's draft, and a spec session's pull request of ADRs, glossary or architecture lines (flow §2). Build tickets aren't. Sections 1 to 5 hold, with these differences. Planning reviews don't get section 10, the rule for build reviewers: no `rule.md` or `bar.md`, and their records keep `--clean` or `--not-clean`. From round 2 they get their own `since.md` or `since.patch` (**The inputs**).

**The inputs,** in a fresh scratch directory for each kind of review, so a spec's review and the same session's pull request never share one: `/tmp/review-<issue>-spec-r<n>/` for a spec's draft, `/tmp/review-<issue>-pr-r<n>/` for a pull request. `<issue>` is the decision ticket, the item's issue, or the map's number for its Destination item (a spec has no number of its own until it's published), else a short name for the work:
- the diff as `diff.patch`, or the spec's draft as `spec.md`: the whole body exactly as it will be published, its `## Decided for you` section and any footer or marker included (a Claude Code cloud session's own footer needn't be: the hash leaves it out, **Records**);
- from round 2, what changed since the round before it, as `since.md` for a spec's draft or `since.patch` for a pull request. Round 1 reads the whole document; a later round reads what changed and what that text cites. `since.md` holds the passages of `spec.md` that changed since the body the round before read (its `spec.md`), each under the heading it sits in, written with `diff -U3 -F '^#' <the round before's spec.md> <this round's spec.md> > /tmp/review-<issue>-spec-r<n>/since.md; [ $? -eq 1 ] || rm -f /tmp/review-<issue>-spec-r<n>/since.md` (`diff` exits 1 when they differ: that is no failure, and any other exit (the same text, or a failure) leaves none). `since.patch` is the pull request's own changes since the commit the round before covered, written as section 1's `since.patch` is, with `<last>` that commit. The whole `spec.md` or `diff.patch` is still given, to read around the change. For an edit after publishing (**An edit after publishing**), the round before's `spec.md` is only a body let through there, and with none, when `since.md` comes out empty, or section 1's recipe fails, write neither: the round reads the whole document, as round 1 does;
- the owner's answers as posted, as `answers.md`: each question round's post copied as posted, its tags, evidence and the checks' findings included (**Fixes**), never the session's summary, with every confirmed replacement line and every comment a check posts (its fixes and what it leaves), even one that lists no fixes. It takes, too, the "Decided for you" lines kept outside the spec's body (a planning pull request's body, a "Breakdown to publish" post, an earlier edit's), and what the owner asked for that raised the work (their words in the item's issue, or an edit's request), tagged **the owner's own words**. They come from the decision ticket, the item's issue or the map's Destination item (a comment on the map naming it). A map's Destination item's spec takes, as well, the answers posted on the map decisions it draws on. Once the spec is published, a review (an edit's, or a spec session's pull request's) takes all of these as well as everything of these kinds posted on the spec's issue: every question round (each edit's so far, this one included, a pull request's, and the breakdown check's, which settle what each ticket builds, not the spec's words), confirmed line and check's comment (below), so a dropped earlier answer is still caught. The whole file is in the order the comments were posted, oldest first, each with its date and where it was posted. Sensitive data (`profile.md`) is left out of them and marked as left out, never posted;
- the ADRs and glossary, all of them, not only the changed ones;
- `pages.md`, as in section 1, and, for a pull request, the pages `WF index reads --base origin/<base>` prints, copied as in section 1 (the overview reaching them through `rules.md` when `project.rules` lists it, and copied with them when it doesn't), so a new page that contradicts an existing one is caught, with the pages the Correctness brief names (below);
- the decision ticket and its map, or the item's issue, as `ticket.md`;
- the project's rules, as `rules.md`.

**The reviewers,** both every round, in one message:
- **Correctness:** the `correctness-reviewer` agent, briefed for a document: check its facts against the code, look for contradictions with other ADRs, the glossary and the architecture documents given (a new page or line that contradicts an existing page), and apply the project's safety rules (a name or other sensitive data where it shouldn't be, a screen given to the wrong reader). It marks each finding with its kind (**What blocks**) and quotes the lines it rests on, the document's and the code's or the rule's, and says which headings it took as the project's safety rules (below), or that it found none. It also reports each of the project's safety rules whose behaviour the document changes, with the rule quoted and its file (**Safety rules this touches**), even when nothing about it is wrong. `reads` finds pages only by the files a change touches, and a planning pull request touches only its ADRs, glossary and architecture pages, files no page's `Covers:` names, so for a pull request the brief also names the pages to read in the repo:
  - for each page the pull request adds or changes, every page `pages.md` lists whose `Covers:` could match a file that page's `Covers:` could match;
  - when the pull request adds or changes the overview (`docs/architecture/README.md`), every page `pages.md` lists, since the overview has no `Covers:` and a cross-cutting rule can contradict any page;
  - the same, every page `pages.md` lists, for a page it adds or changes that has no `Covers:` line.
- **Spec:** a general-purpose agent with its own brief, since `code-review`'s Spec axis compares code to a ticket: read the ADRs, glossary and architecture lines, or the spec's draft, against `answers.md`, word for word, and report anything the owner said that is dropped, reworded into a different meaning, or stated as settled where the owner left it open, and anything recorded as the owner's that they didn't say. An answer tagged **accepted recommendation** counts as the owner's, in the words of the recommendation they accepted. Its brief also says that each post's evidence and the checks' findings aren't the owner's words: never report them as dropped, or as the owner's. A confirmed replacement line ("answer 34 replaces 7: confirmed") settles which answer stands, and so does a fix listed in a question round's post, or in a check's comment, with no objection from the owner after it, and a "Decided for you" line as **Both briefs** (below) says. A conflict such a comment lists as left open is settled by neither, nor by later words, until the owner answers it in a later question round or a confirmed line, or a "Decided for you" line settles it (**Both briefs**): until then, report a draft that states it as settled. The breakdown check's rounds settle what each ticket builds: never report them as dropped from the spec. Only where none of these applies, and the owner's later words plainly change an earlier answer, the later words stand; where it's unclear whether they do, report it, so it goes to the owner when it is one of the three kinds (**Fixes**). It marks each finding with its kind (**What blocks**) and quotes the lines it rests on, the document's and the answer's. It also reports each of the project's safety rules whose behaviour the document changes, with the rule quoted and its file (**Safety rules this touches**), even when nothing about it is wrong; `rules.md` is among its inputs for this.

**Both briefs** also tell both reviewers: mark each finding of the six kinds whose fix would raise a question as one of the three kinds (flow, "Decision questions", **The three kinds**) or as the session's to decide, the third kind when you can't tell. A "Decided for you" line (**Decided for you**) that names the accepted recommendation it replaces settles that answer, as a listed fix does, unless the owner objected after it: never report that answer as dropped. A line that would replace an answer tagged **the owner's own words** settles nothing: report it, as kind 1.

No Standards reviewer and no explorer: there is no code to hold to the standards and nothing to use.

**A later round's briefs,** from round 2, when it is given `since.md` or `since.patch`: both briefs say to read it and what it cites (the answers, ADRs, glossary entries, rules and passages it names), with the whole document to read around it, and to report findings on the changed text, and on unchanged text only where the change makes it wrong (a contradiction it creates, an answer it drops). They also read the whole document, whatever changed, against each finding of the six kinds `previous.md` lists, reporting again, with its kind, one still there, and against each answer posted since the round before, which the brief names, reporting one the document drops or changes that no "Decided for you" line settles (**Both briefs**). A finding `previous.md` lists as waiting for the owner (**Fixes**) is the batch's: never report it again, since the batch's check reads it against the current draft. With neither file, the whole document is new to the round. For a spec under its safety rules (**Rounds**), the Correctness brief also says to read the whole document against each rule on its "Safety rules this touches:" line, every round, whatever changed.

**What blocks.** Each reviewer marks every finding as one of six kinds, quoting the lines it rests on (the document's, and the answer's, the code's or the rule's):
1. an owner's answer dropped, changed in meaning, or made up (stated as theirs, or as settled where they left it open);
2. a wrong fact;
3. a contradiction, inside the document or with the project's written decisions and rules (its ADRs, glossary, architecture documents and `rules.md`);
4. a safety problem, a breach of one of the project's safety rules among them;
5. a plan that can't work as written;
6. the loss of a protection the system has today.

Any other finding is a **note**: wording, a citation, an edge case the plan works without. A finding that quotes no lines is a note, whatever kind it names. The reviewer assigns the kind, and the session never moves a finding from a kind to a note. When the session thinks a finding is wrong, it says so beside the finding where the round is reported (the pull request's body, or the spec's handover), and the finding still counts. A round is clean when it has no finding of the six kinds; a finding waiting for the batch (**Fixes**) doesn't count, so a round with no other finding of the six kinds is clean. For a spec under its safety rules, a finding whose question goes to its batch counts, so the next round runs and reads the answers (**Rounds**). This holds for every planning review: a spec's draft, a map decision's pull request, and a spec session's pull request of ADRs, glossary or architecture lines.

**The project's safety rules** are the rules its rule documents (`project.rules`, copied into `rules.md`) list under a heading that names safety, security or what must not break ("Safety rules", "Security", "Must not break"), and `profile.md`'s sensitive-data and secrets sections. They need not be about safety in the narrow sense: a rule about money, stored data, a public interface, approved wording or a legal duty is one when the project lists it there. A rule listed elsewhere is not one, however firmly it is written, and a project that lists none has none. A safety problem is wider than the list: a reviewer still reports one that no listed rule names, as today. Each round's report (the pull request's body, or the spec's handover) says which headings it took as the project's safety rules, or that it found none.

**Safety rules this touches.** A spec whose behaviour falls under one of the project's safety rules keeps a stricter review (**Rounds**). Whoever sees it first names the rule, quoted, with its file: any read of `planning-checker` (the check before each round, the end check, the one read after the last round, or the breakdown check or its re-read), or either reviewer, in any round. Say the project is a notes app that must never show one person's notes to another, a rule listed under its "Safety rules", and a spec adds shared notebooks: the rule is named. The session then writes one line in the spec's body, under its Further Notes: "Safety rules this touches:" with each rule's first words and its file ("Never show one person's notes … (`docs/rules.md`)"). Its batch then comes with each round that raises one, before the next round (**Rounds**). Once a check or a reviewer has named a rule, the session doesn't remove the line, or a rule on it: when it thinks a naming is wrong, it says so beside it, and the owner decides. A project that lists no safety rules gets none of this: its specs get the standard rounds.

**Rounds:** both reviewers run every round, until a round is clean (**What blocks**), up to the profile's `run.review_rounds`. The limit counts once, for a document's whole life: its rounds are counted from round 1 of its draft, in whichever session they ran (**The count across sessions**). The round after the limit doesn't run. An edit after publishing gets its one round outside the limit (**An edit after publishing**), and so does the one round on lost findings (**The count across sessions**). So does the one round under the new rule: a spec, or a draft whose rounds were used up, whose last round under the old rule (a record from before ADR 0003's rule, `workflow ready`'s "has no clean review") wasn't clean gets one whole-document round, which doesn't count toward the limit. It is offered (`start`, `next`), never run unasked, and its spec record carries the next round number. Its record, clean or not, lifts that note, and what it leaves open is listed as **Open findings** says. Planning runs in attended sessions, never in a ticket session, so no briefing's rounds apply, and the light review doesn't either. Anything still open after the last round goes to the owner: in the pull request's body, or, for a spec, in the handover. A spec whose last round wasn't clean is fixed and published all the same, with its open findings listed (**Open findings**): they hold only the tickets they name, and `workflow ready` gives its other tickets no note. **A spec under its safety rules** (its body has the "Safety rules this touches:" line) is the exception: every round, the Correctness reviewer also reads the whole document against the named rules, as well as what changed; its batch comes with each round that raises one, before the next round (**Fixes**); its rounds go on past `run.review_rounds` until one has no finding of the six kinds; and after five rounds (or `run.review_rounds`, when that is higher) that weren't clean, the session asks the owner one question, on its own: **Another round**, **Publish with what is open** or **Stop**, asked again after each further round that isn't clean. It is never asked after a round that first names a rule: the next round runs. Each answer is posted with the agents' marker, as `Planning round <n>: the owner chose <choice>`, `<n>` the round it follows, where that round's result line goes (after an edit, on the spec's issue; a draft's **Publish with what is open** on the spec's issue too, once it's published). It is posted at once, but **Publish with what is open** only once that round's open findings, with the one read's, are in the spec's "Open findings" comment (after an edit, with the edited body saved). A session that carries on reads it, counting only one with that marker from an account with write access, and any round numbered after it, before offering another round. **Stop** ends the rounds there: a draft isn't published, and after an edit, its held tickets stay held until a later round on the spec's current body has no finding of the six kinds. A rule first named in a later round is read against from that round on. A rule first named where no round follows that reads the whole document against it (in a clean round (**What blocks**), or by a read after the rounds: the one read after the last round, or the breakdown check or its re-read) sends the spec to one more round that does, its rounds going on from there as above, before any ticket is ready: a round of the draft before it's published, or, once it's published, an edit's rounds (**An edit after publishing**). All its tickets wait (**Open findings**), whatever the owner chose (`start`, "Spec", step 3). Every other spec, and every spec on a project that lists no safety rules, gets the standard rounds.

**The count across sessions.** A round's records wait in `/tmp` until the spec is published or the pull request opens (**Records**), so a later session can't count them. The count is kept on GitHub, where that document's question rounds go (**Fixes**): for a spec's draft, the item's issue (for a map's Destination item, a comment on the map naming it); for a pull request, the decision ticket, or, for a spec session's, the spec's issue. Before a round's reviewers start, post `Planning round <n> of the draft: started` (for a pull request, `of the pull request`, whatever branch it will open from): no round runs until its `started` line is posted. Once its `record.md` is written, before its fixes, post its result: `clean` (or `not clean`) in place of `started`. `answers.md` never takes these lines. Once the draft has a "Safety rules this touches:" line, each line carries it. A result line also carries every safety rule that round's reviewers named, whether or not the draft has the line yet. A rule a `planning-checker` read first names is posted there at once, on a line of its own. A later session that reads either writes them into the body: the draft is under its safety rules (**Rounds**). A draft's result also lists, below its line, each finding of that round whose question waits for the batch (**Fixes**), any the session adds among them (decided before posting), each as `Waiting: round <n>, finding <k>` with its kind, the lines it quotes and its question, sensitive data (`profile.md`) left out and marked as left out, so the result line ends as it would without them. The batch's post names, beside each question, the `round <n>, finding <k>` it asks, and each finding it dropped, with why (**Fixes**), so it shows no round a line doesn't name. Before its first round, a session that picks up an unpublished draft or a pull request not yet opened reads these lines and goes on from the highest `started` line: its next round is that number plus one, never 1, and at the limit it runs none (**Rounds**). It asks, in its batch, each waiting finding no posted question round names (under its safety rules, before its next round, or before publishing when none follows; otherwise after its last round, before publishing), so a session that stops before the batch loses none, and never asks again one a posted question round names: asked once, left open or unanswered it is an open finding (**Open findings**), and one the batch's post names as dropped was never asked and is not open. For a pull request, lines posted before an earlier planning pull request from that issue opened aren't its own. It counts only posts by an account with write access: these lines, the `count not found` line, and any post that shows a round ran. An earlier session's records are lost with its `/tmp`: their lines stand for them. An opened planning pull request goes on counting by these lines: its body names the rounds whose records were lost, and `merge-check`'s `no_review` on it runs no round past the limit: the owner merges it on the lines. A round with a `started` line and no result counts as run and not clean. When the last round wasn't clean, or its result is unknown, and its findings aren't in this session, the "Open findings" comment lists that as one finding that touches no criterion (**Open findings**). No edit fixes it: it gets the one round on lost findings, a whole-document round on the spec's current body, offered (`start`), never run unasked, and no round follows it, unless the spec is under its safety rules or that round first names a rule: then its rounds go on as **Rounds** says. What it leaves open is listed by name (**Open findings**) before its record is posted, and what the one read after it finds wrong before the read's record is. Its record, clean or not, closes that finding, once the one read after it is recorded (where there is one), and when either first names a rule, each ticket not claimed or built is held first (`start`, "Spec", step 3, **A spec under its safety rules**). For a pull request, its body says the last round wasn't clean (or its result is unknown) and its findings were lost. The one round under the new rule (**Rounds**) posts its lines too, each ending `, the one round under the new rule`, and no round follows it. With no line, and no post that shows a round ran, the draft has had none. **When it can't find the count** (the lines skip a number, or another post shows a round ran that no line names, such as a question round a planning round's fix raised, other than a batch), it runs no round: it takes the limit as reached, and posts `Planning rounds of the draft: count not found, no further round` (for a pull request, `of the pull request`), which a later session reads the same way. It goes on as after a last round: it publishes the draft (or offers the pull request) with what is open named in the handover, which says the count wasn't found. Without the last round's copy of `spec.md` (**One read after the last round**), there is no one read, so the published body has no record, and `workflow ready` notes that no review has read it. **A spec under its safety rules** has no limit to reach: with its count not found, it posts no such line, and goes on as **Rounds** says after five rounds, numbering rounds on from the highest a line or post names.

**Fixes:** for findings of the six kinds, the session fixes wording, facts and omissions itself. A fix that would change what a decision means is put to the owner as a question first only when that question is one of the three kinds (flow, "Decision questions", **The three kinds**): those the reviewers mark, and any the session adds, since it may add to them and never takes from them. Any other the session decides and writes as a "Decided for you" line (**Decided for you**). For a spec's draft, these questions wait for **the batch**, one question round asked after the last round and before the spec is published: until then, each finding behind one is listed in the next round's `previous.md` as waiting for the owner, in each round's report (the handover, or the pull request's body) and below a draft's result line (**The count across sessions**), so a session that stops before the batch loses none. A spec under its safety rules gets its batch with each round that raises one, before the next round, since the next round needs the answers; once a rule is first named, the findings still waiting join the batch before the next round. In every batch, a waiting finding the current draft no longer contains (a later round's fix rewrote or removed the lines it quotes, or the problem in them) is dropped from the batch, or, where the problem is still there, its question reworded to the current text, before the batch is asked, only as its check says: when the check fails, none is dropped. A batch with no question left is posted all the same, naming each finding it dropped, with why. Of the notes, the session makes the notes that are a plain correction together with the round's other fixes, and lists the rest in the handover or the pull request's body. A note never sends a question to the owner. These questions are decision questions, under every rule of the flow's section (flow, "Decision questions"). Among those rules, each recommendation carries its evidence, and "yes to all" answers only the questions with a recommendation. The batch, as each question round, waits for its check before it's asked (**Before each question round**, below), with **Leave them open** among its options. Each question round is posted as soon as it's answered, with each question (in the batch, beside the `round <n>, finding <k>` it asks, and each finding it dropped, with why), its recommendation and evidence, the checks' findings, and the owner's reply quoted word for word, tagged **accepted recommendation** or **the owner's own words**. A replacement or narrowing the owner confirmed is posted as a plain line ("answer 34 replaces 7: confirmed"). A question round, the batch among them, goes where the answers are posted (the decision ticket, the item's issue or the map's Destination item), or, once the spec is published, on the spec's issue: an edit's question rounds, and those of a spec session's pull request.

**Decided for you.** A spec's `## Decided for you` section is the last in its body, after Further Notes; for a pull request, the lines go in its body. Each line reads `- **Dn.** …`, numbered on from the last D-number used anywhere for the spec (its body, its tickets' `## Decided for you`, the "Breakdown to publish" post, earlier edits), so no two lines share a number, and gives what it rests on, what it gives up and what would make it wrong. A line that replaces a recommendation the owner accepted names that answer ("replaces answer 4"), and stands unless the owner objects. Sensitive data (`profile.md`) is left out of the section and marked as left out.

**Before each question round:** each question round **Fixes** sends waits for its check, one read by `planning-checker` of its recommendations (with none, its options and what each gives up), before the owner sees it (flow, "Decision questions", **The checks**). It is the check `start`'s "Before each round" gives every round of decision questions but a check's own, so whether `start` or this section asks the question round, it gets this one read, never two. Fill `/tmp/plan-check-<issue>-round-<n>/` (`<issue>` being where the question round will be posted) as the agent's "Your inputs" says, with the inputs `start`'s rule lists. Put in the question round's questions as you're about to ask them, each with its recommendation and evidence, and every post of the kinds `answers.md` takes, as posted so far, the checks' own posts included and any question round posted since this planning round's `answers.md` was built. Add what the owner asked for that raised the round, word for word, tagged **the owner's own words**: their words in the item's issue (for a map decision or a map's Destination item, the map's own item's issue), or the change they asked for in an edit after publishing. Add the rest as it is written, untagged: the item's issue, the map's Destination item or the decision ticket, and once the spec is published, its body as published. For a question a planning round's fix raises, also add the draft or diff that round reviewed and the finding behind the question, and for the batch the current draft, as `start`'s rule says. The checker reads them against the code, the ADRs, the earlier answers and the project's rules. Each finding either changes the recommendation (a **fix**, or an **ask** showing your own recommendation was wrong), drops or rewords its batch question (**Fixes**), or is shown beside its question as "Check: …", in plain words with its example. A finding about no question in the round, a change that leaves no basis for a "(Recommended)", and a "Check: …" about the owner's own words are handled as `start`'s rule says. Then ask the question round as its check left it. Its check is never repeated: the one read covers what you changed from its findings and each question asked on its own after the round, and what the answers changed is read by the next planning round or, after the last, by the one read after it (below) for a spec's draft or an edit, and for a pull request as **A pull request's last question rounds** (below) says, never by this check again. If the read fails, try it once more, and if it fails again, ask the question round all the same and say in its post that it wasn't checked, and why. Its post lists the check's findings, each with whether it changed the recommendation, dropped or reworded its question, was shown as "Check: …" or was a fix made outside the round, or says "nothing found" (or "not checked", with why).

**One read after the last round.** The session changes the body after its last round: that round's fixes, the notes it corrects, the new "Decided for you" lines and what the batch's answers changed. Before publishing (for an edit after publishing, before its body is saved), `planning-checker` reads once what changed since the last round's body, and asks nothing: `since.md`, written with **The inputs**' recipe from the copy of the last round's `spec.md` kept before its fixes (`/tmp/plan-check-<issue>-after/round.md`, **Records**) to the body about to be published, into `/tmp/plan-check-<issue>-after/`, never over the round's own `since.md`, with the whole body, `answers.md` (the batch's post and the owner's request, tagged, among it) and the last round's findings. What it finds wrong the session fixes and lists in the handover, marked open. A line it finds that would replace the owner's own words settles nothing (**Decided for you**): it is listed there, marked open, never asked, since the batch has passed. It isn't a planning round, and nothing reads its result again, a rule it first names excepted (**Rounds**). It is recorded, so the published body isn't noted as unread: a spec record for the published body with `--reviewers checker` (**Records**), `--clean` when the read found nothing wrong. With nothing changed since the last round, there is no read and no extra record.

**A pull request's last question rounds.** A planning pull request's question rounds sent after its last round (a question its last round's fix raises) get one re-read before it's offered: `planning-checker` reads only what changed in the pull request since its last round's diff (that round's fixes, those rounds' checks' fixes and what their answers changed), against the rest, and asks nothing, in `/tmp/plan-check-<issue>-reread-<n>/` (`<issue>` where they were posted: the decision ticket, or for a spec session's, the spec's issue), with the pull request's diff, the fixes the last round's report lists and `answers.md`, those rounds' posts and what the owner asked for, tagged **the owner's own words**, among it. The session makes its **fix** findings and lists them, with what's left (its **ask** findings and each question of those rounds left open or unanswered), in one comment headed "Re-read" on that issue straight after it (flow, "Decision questions", **Each read's fixes** and **What's left**); for a map decision, what's left goes into its resolution comment too. A session that carries on runs it only when no "Re-read" post follows those rounds' posts. With no question round after the last round, there is no re-read.

**Open findings.** A finding of the six kinds is open when the last round found it and its fixes didn't settle it: one waiting on the owner's answer, one not fixed, or a fix or line the one read found wrong, a line that would replace the owner's own words among them. A spec's batch question left open or unanswered is an open finding too, whichever round raised it; one the batch's post names as dropped is not. The session lists them in one comment on the spec's issue, headed "Open findings" (`start`, "Spec", step 2): each one's kind, the lines it quotes, and the acceptance criteria it touches, or that it touches no criterion. Sensitive data (`profile.md`) is left out of it and marked as left out. With none open, there is no comment. A build ticket waits only when an open finding touches one of its criteria, and a finding that touches none holds all the spec's tickets (`start`, "Spec", step 3). A finding is closed by an edit to the spec that fixes it, once the edit's one round (for a spec under its safety rules, its rounds) confirms it, or, when its question is the owner's, asked in the edit's batch, the one read after the batch. Beyond that, every build ticket of a spec under its safety rules waits (**Rounds**): until a round on its current body has no finding of the six kinds, that round with the one read after it, on the body as published (its `--reviewers checker` record), counting as one. After the owner's **Publish with what is open**, while it counts (`start`, "Spec", step 3, **A spec under its safety rules**), they wait until each open finding is closed, as any open finding is.

**The old-rule read.** A project's first three specs under a safety rule, after the update that brings this in, each get one more round, read as the rule before ADR 0003 read: both reviewers, with round 1's inputs in `/tmp/review-<spec>-old-rule/`, the whole document, every finding counted, each marked with its kind or as a note. It isn't one of the spec's rounds and gets no spec record. It posts no `started` or result line, and no count (**The count across sessions**) takes it as a round. It runs once the spec is published, after a round on its current body has no finding of the six kinds (with the one read after it recorded, where there is one) or the owner's **Publish with what is open** counts (`start`, "Spec", step 3), and before its safety hold is released. A spec owes it while the project has fewer than three spec issues with an "Old-rule read" comment and it has none, counting only those from an account with write access. Whatever releases the hold runs it first while the spec still owes it: step 3 at publishing, the carrying-on row and **Closing an open finding** (`start`). It reads the body as published then: the body it read. Its findings are posted on the spec's issue in one comment headed "Old-rule read", and beside each, whether the new rounds had found it (the round, "not found", or "unknown" when their findings are lost). A finding of the six kinds among them is an open finding (**Open findings**), never fixed in the body it read: it is added to the spec's "Open findings" comment (posting the comment if there is none), holds tickets like any other, and is closed by an edit (**An edit after publishing**). The "Old-rule read" comment is posted last, once each such finding is in "Open findings" and the published tickets it holds are held, so a session that stops before then still owes the read. At publishing (`start`'s step 3), it is posted instead before **Then publish** posts "Breakdown to publish", once each such finding is in "Open findings": a stop after the comment leaves each finding to hold its tickets in the post the next session makes, and a stop after the post leaves no read owed, the session that carries on publishing them held, as posted. The count is the project's spec issues that carry an "Old-rule read" comment from an account with write access: with three, there is no fourth.

**Records:** after every round, whatever it found (section 4's rules on refusals hold):
- a decision's or a spec session's pull request gets a round record on its commit, kept until the pull request opens (section 4, "No pull request yet"):

  ```
  WF review-record --kind round --round <n> --commit <sha> --reviewers spec,correctness --clean > /tmp/review-<issue>-pr-r<n>/record.md
  ```
- a spec gets a spec record keyed to its body, the SHA-256 of `spec.md` in place of a commit (each round's record is for the body that round read around, its whole `spec.md`, never `since.md`), posted on the spec's issue once it is published, oldest first:

  ```
  WF review-record --kind spec --round <n> --body /tmp/review-<issue>-spec-r<n>/spec.md --reviewers spec,correctness --clean > /tmp/review-<issue>-spec-r<n>/record.md
  ```

  (`--not-clean`, for either record, only when the round isn't clean as **What blocks** says: a finding waiting for the batch leaves it `--clean`, but for a spec under its safety rules a finding whose question goes to its batch makes it `--not-clean`, so the next round runs and reads the answers; notes alone leave it `--clean`.)
- the one read after the last round (**One read after the last round**) gets a spec record for the published body, with the last round's number, posted after the rounds' records: `WF review-record --kind spec --round <n> --body /tmp/review-<issue>-spec-check/published.md --reviewers checker --clean > /tmp/plan-check-<issue>-after/record.md` (`--not-clean` when it found something wrong). `checker` is recorded alone, and only on a spec record. It counts as a read of that body.

  What `workflow ready` notes on a spec's ready tickets, from the latest spec record for its current body from an account with write access: with none, "spec #<n>: no review has read its current body" (never reviewed, or edited since), which a round or the one read on that body lifts; with one that isn't clean and was posted before ADR 0003's rule came in (the kit's second cutoff), "spec #<n> has no clean review: check it before building", which the one round under the new rule lifts (**Rounds**); with a clean one, or one that isn't clean from on or after the cutoff, no note, since its open findings hold the tickets they name.

  Once the last round's `record.md` is written, and before anything changes its `spec.md`, keep a copy of that body for the one read (**One read after the last round**): `mkdir -p /tmp/plan-check-<issue>-after && cp /tmp/review-<issue>-spec-r<n>/spec.md /tmp/plan-check-<issue>-after/round.md`. Publish the last round's `spec.md` as is. After a last round that wasn't clean (**Rounds**), make the fixes in that same `spec.md`, once its `record.md` is written, and publish that. What the batch, sent after that round, changes goes into that same `spec.md` before the body is published (for an edit, saved), for the one read (**One read after the last round**); a batch question left open goes to **Open findings**. Before posting the records, check nothing changed on the way. Make its directory (`mkdir -p /tmp/review-<issue>-spec-check`) and save the published body as GitHub returns it, never retyped (`gh api repos/<repo>/issues/<spec> --jq .body > /tmp/review-<issue>-spec-check/published.md`, or the GitHub MCP tools' `body` written to that file as is). Then print the full hash of each file, never writing a `record.md`: `review-record` reads them as a spec record does (line endings made `\n`, a cloud session's footer left out), which a plain `sha256sum` wouldn't:

  ```
  WF review-record --kind spec --round 1 --body /tmp/review-<issue>-spec-check/published.md --reviewers spec --clean | grep -o 'body=[0-9a-f]*'
  WF review-record --kind spec --round 1 --body /tmp/review-<issue>-spec-r<n>/spec.md --reviewers spec --clean | grep -o 'body=[0-9a-f]*'
  ```

  The two must match. A Claude Code cloud session's GitHub tools, `gh api` among them, add their footer to every body they write, editing it back included: a blank line, `---`, then `_Generated by [Claude Code](https://claude.ai/code)_`. The hash leaves out exactly that footer at the very end (repeated, too), so it never makes the two differ, and needn't be in `spec.md`. Any other difference counts. Each line must print a `body=` line: one that prints nothing was refused (its message is on stderr), and two empty lines are no match. If they don't match (another footer, a tool's edit), edit the body back to the file's text and check again; if it still differs, post no records and say so in the handover. Nothing waits to go on the spec's issue before the records: each question round was posted as soon as it was answered (**Fixes**), a spec with nowhere else to post having filed an item's issue first (flow §2).

**An edit after publishing** (the guided start's "Edit the spec first", a later change to the spec) makes it read as unreviewed: the edited body gets another planning round, its own spec record, before any tickets are written from it. It is one round, whatever rounds the spec has had, and its spec record carries the next round number after the spec's last record; with no spec record on the spec's issue, the next after the highest round a `started` line or other post on the item's issue names (for a map's Destination item, the map's comments naming it), counted as **The count across sessions** says. The one round on lost findings is numbered the same way. Its round is on its change, given `since.md` only against a body a round read: before the edit is saved, save the spec's body as GitHub returns it (`gh api repos/<repo>/issues/<spec> --jq .body > /tmp/review-<spec>-before.md`) and print its hash as **Records** does. When it matches the `body=` of the spec's last spec record from a round (its latest from an account with write access whose reviewers aren't `checker` alone), that round was clean and no finding is open (**Open findings**), that file is the round before's `spec.md` in **The inputs**' recipe. Otherwise (no such record, a last round that wasn't clean, an open finding, a body changed since it, on GitHub or by fixes made after its round, or one saved after the edit), write no `since.md`: its round then reads the whole document, as round 1 does. No second round follows it: what it leaves open is named in a comment on the spec's issue, posted with its record (the spec's "Open findings" comment, added to), and holds the tickets it names that aren't claimed or built (**Open findings**). An open finding it confirms fixed is closed. The edited body reads as unreviewed until that round is recorded. It asks no decision question before its round. First post the owner's request for the change on the spec's issue, with any change they make to it at `start`'s **Change it**, quoted word for word and tagged **the owner's own words**, any sensitive data (`profile.md`) left out and marked as left out, so its round reads it. Then draft the edit, writing what isn't one of the three kinds as "Decided for you" lines, numbered on (**Decided for you**), and run its round. Then one batch (**Fixes**) holds the three kinds from both the owner's request and its round, checked before it's asked (**Before each question round**), with **Leave them open** among its options, and posted on the spec's issue as soon as it's answered. For a spec under its safety rules, the batch comes with each round that raises one, before the next round, and the request's three kinds are its first round's findings whose question goes to its batch, so the next round runs and reads the answers (**What blocks**). Then comes the one read (**One read after the last round**), and the edited body is saved after it. An edit to a spec under its safety rules gets rounds until one has no finding of the six kinds, not the one round other edits get, the owner choosing after five of them as **Rounds** says, and its tickets that aren't claimed or built are held meanwhile (`start`, "Spec", step 3, **A spec under its safety rules**). The same holds when an edit's round is the first to name a rule.

## The research check and the look

A research pull request (every file under `docs/research/`, the flow's "Research" section) gets neither sections 1 to 7 nor section 10: no Standards, Spec or Correctness reviewer, no explorer, and no rule for build reviewers. It gets the research check and, when `workflow merge-check` asks for it, the look, one pass each, never rounds until clean. What each one reads is the flow's "Research" section's (its research check rule), and how their records count at merge is flow §4 item 4's (**A pull request of research notes**): this section is only how to run them. The `study` skill runs them for a study's note; for a fact note, the session that opened its research pull request does.

- **The research check,** when `merge-check` gives `research_none`: one `research-checker` agent (`pairnexus-workflow:research-checker` as a plugin), one pass. Before it starts, make its scratch directory outside the repo, `/tmp/research-<topic>-check/`, and write `git rev-parse HEAD` to `commit.txt` there: the commit it reads, never one made after. Give it the topic's folder, `docs/research/<topic>/`, with the note and its saved copies, and whatever else its file asks for. It reads the saved copies, never a live page. The agent's own file (`.claude/agents/research-checker.md` vendored, `agents/research-checker.md` in the plugin) says how it reads a note's claims and what it reports: follow it, and don't restate it in its brief. The check is clean when the first line of its result is `Result: clean`. A claim it found wrong or a fault (a source not saved, or no source) makes it `Result: not clean`; a finding it didn't check doesn't.
- **The comment:** the checker posts nothing, so post its result as one comment on the pull request: the research record first, then the claims it found wrong and the faults, and any finding not checked, listed as it reported them. The record comes first because the record reader stops at the first code fence, and a claim may quote one. Write the record, with `<sha>` from `commit.txt` (section 4's rules on refusals and `--base` hold):

  ```
  WF review-record --kind research --round 1 --commit <sha> --reviewers research --clean > /tmp/research-<topic>-check/record.md
  ```

  (`--not-clean` when its result is `Result: not clean`.) Then write `comment.md` in the same directory, `record.md` as it is (it already carries `<!-- workflow:agent -->`) with the listed claims and faults after it, and post `comment.md` in the next command, never in the command that writes it (`gh api repos/<repo>/issues/<pr>/comments -F body=@/tmp/research-<topic>-check/comment.md`, the path written out in full).
- **The look,** when `merge-check` gives `research_needs_look`: after a research check that wasn't clean, or a change to the note since it. Fix the claims and faults the research check listed, then commit and push. Make the look's scratch directory, `/tmp/research-<topic>-look/`, with its own `commit.txt` as above, and give a fresh `research-checker`, one pass, the topic's folder and whatever else its file asks for, as for the check (the list of what the owner brought in, or, in a later session that doesn't have it, that the list isn't available), and:
  - `changed.patch`: the lines changed since the research check, the pull request's own changes only, written as section 1's `since.patch` is, with `<last>` the research check's commit;
  - `claims.md`: the claims and faults the research check listed, as its comment gave them (none after a clean check).

  When no `changed.patch` can be written (section 1's recipe fails), run no look and post no look record, and tell the owner why.

  A listed claim or fault whose line didn't change counts as still wrong, whatever the checker says of it. Its line changed only when an added (`+`) or removed (`-`) line of `changed.patch` holds it: a context line around a change doesn't count. The look is clean when no claim is still wrong and no fault is still there, else not clean. Post its comment as for the check, with `--round 2` and its own directory, except that what follows the record is every claim still wrong and every fault still there: those the checker reported, and each listed claim or fault whose line didn't change.
- **The mark,** after the look and never before: when the look isn't clean (`research_needs_marks`), add the mark that flow §4 item 4 gives at the end of each line holding a claim it found still wrong or a fault still there, then commit and push. Change nothing else: only marks after the look, and there is no further round. Anything more (`research_more_than_marks`) is taken out, or moved to a new research pull request.

## 9. The findings table (for the PR body)

| # | Round | Reviewer | Finding | Outcome |
|---|---|---|---|---|
| 1 | 1 | Correctness | A not-planned blocker reads as done | Fixed in abc1234, test `test_blockers_not_planned` |
| 2 | 1 | Spec | No `Area:` on the new tickets | Not a problem: the spec makes areas optional for one-off tickets |

Under the rule (section 10), the table gains the mark and the part after the reviewer. A security finding's row names only its area, in every column: its part, its finding and its outcome, the test's name included.

| # | Round | Reviewer | Mark | Part | Finding | Outcome |
|---|---|---|---|---|---|---|
| 1 | 1 | Correctness | blocks | the blocker check | A not-planned blocker reads as done | Fixed in abc1234, test `test_blockers_not_planned` |
| 2 | 1 | Standards | note | wording | "Sync" where the glossary says "update" | Noted |

## 10. The rule for build reviewers

This section is copied, as it is, into each build review's scratch directory as `rule.md` (section 1), so keep it the last section. Every build reviewer follows it: Standards, Spec, Correctness, the security review and the explorer, in rounds and passes, the light and small reviews included. Planning reviews (section 8) don't get it.

**When it applies:** once `build-ticket` says build reviews follow it; in a run, only when the briefing has a "Findings:" line, since a run keeps the rule it started with. That line is the template's, naming rule 2, as `build-ticket` §3's "Which rule" says, never the words in the conductor's notes. In attended work, `build-ticket` says they always do. Until then, build reviews keep today's rule: no `rule.md`, and records with `--clean` or `--not-clean`. Under the rule, every build review's record is written with `--findings` (section 4).

**Your inputs,** in the scratch directory beside `diff.patch`, `ticket.md` and `rules.md`:
- the architecture documents given: the overview, in `rules.md`, and the pages copied under `docs/architecture/`, each at its path in the project (those covering the files the change touches, and any that covers nothing yet). Their rules are written rules, like those in `rules.md`.
- `pages.md`, beside them: every page's file, `Covers:`, interface and helpers.
- `run.md`, in a run: the ticket's area and its globs, what runs alongside it, and the protected paths.
- `bar.md`: the ticket's bar: what it must handle, what it does when it can't be sure (its fail-closed form), and the limits it accepts; "None" when it has none.
- `previous.md`, from the second review: the earlier reviews' findings, each with its number in its review's record, its mark, its part and what was done; the contests for you to rule on; the parts that took the fail-closed form or were split out; and the criteria moved by a split.
- `since.patch`, from the second review: the pull request's own changes since the last review, with the base branch's changes left out.

**Marks.** Mark each finding:
- **blocks:** it holds the merge until it is fixed. It needs a reproducer (below); without one, mark it a note.
- **a ticket to fix it** (`ticket`): a real defect that goes to a ticket of its own, built next, not in this pull request: one outside the change above the floor (**The floor**, below), a copy of existing logic the reuse rule lets through (moving the logic into one shared helper would touch another area's files during a run, or a protected path: `run.md` names them in a run; outside a run, only a protected path counts, from the profile's `guard.protected_paths`), or, from the second review, a finding that would otherwise block, on lines already reviewed, that isn't one of the kinds that still block (below).
- **note:** a preference no written rule backs, a gap the bar accepts, a finding on a moved criterion, a finding that would block but has no reproducer, or a finding outside the change below the floor (with `known: true`). Noted in the findings table; it neither blocks nor gets a ticket.

The mark isn't the severity. Severity: critical, important or minor. "Critical" is the top severity; it never means blocks. A minor finding can block, and a critical one with no reproducer is a note.

**The floor.** A finding about code the change neither touches nor reaches, or about a written rule (`rules.md` or an architecture document given) broken outside the change's own lines, is marked a ticket to fix it only when it is:
- a security or safety problem (a breach of one of the project's safety rules is one);
- with a reproducer, lost or exposed data;
- with a reproducer, a broken or flaky test, or a required check that fails.

The reviewer places each finding against the floor, never the session. Anything else of that kind is marked **note**, with `known: true` in its entry, so the session lists it on the project's "Known defects" issue. Name a ticket's kind as its floor: `security`, `safety`, `data` or `test`. A security or safety problem in code already on the base branch is marked `security: main`, with its area, with or without a reproducer, and goes to the owner as **Security** (below) says: its ticket is the owner's, and its details stay out of public posts. A security problem the change adds (`security: change`) marked a ticket to fix it takes the floor `security`, with its area: it is never filed (no `issue`), but fixed in the pull request, since it still blocks, so its review is not clean. A ticket for a protected path is an owner task, as `build-ticket` files it. The floor doesn't govern a copy the reuse rule lets through (floor `reuse`) or a finding on lines already reviewed (floor `late`): both stay marked a ticket to fix it, as above.

**The project's safety rules** are the rules its rule documents (`project.rules`, copied into `rules.md`) list under a heading that names safety, security or what must not break ("Safety rules", "Security", "Must not break"), and `profile.md`'s sensitive-data and secrets sections. They need not be about safety in the narrow sense: a rule about money, stored data, a public interface, approved wording or a legal duty is one when the project lists it there. A rule listed elsewhere is not one, however firmly it is written, and a project that lists none has none. A safety problem is wider than the list: report one that no listed rule names.

**Reproducers.** A finding marked blocks gives one, and so do a security problem the change adds marked a ticket to fix it, which blocks too, and a ticket with the floor `data` or `test`, by what it is about:
- code: an input, and the result it should give;
- skill or doc text: a concrete scenario, and the two lines that answer it differently;
- an unmet acceptance criterion or untested behaviour: the criterion or behaviour quoted, and the test that should exist;
- a breach of a written rule: the rule quoted, and the line that breaks it.

No reproducer: the finding is a note, whatever its severity.

**The part.** Name the part of the change each finding is about: a short name, at most 80 characters, one line, no backtick or `~~~`, such as "the requeue order". When `previous.md` names the same part, reuse its name exactly, character for character; give a new name only to a part no earlier review named. Say, too, whether the bar's fail-closed form covers the part: the part could do what `bar.md` says the change does when it can't be sure.

**What blocks.** A finding with a reproducer blocks when it is:
- a defect in the change's own lines;
- something the change breaks elsewhere (a regression in code it reaches);
- something the change makes reachable;
- an acceptance criterion not met;
- new behaviour without a test;
- a safety breach the change adds;
- a security problem the change adds;
- a breach of a written rule (`rules.md` or an architecture document given) in the change's own lines.

`docs/architecture/` is never another area's files: lines there are always the change's own, whatever an area's globs match, so a move that touches them is never one the reuse rule lets through.

Where the hunt stops:
- **The bar:** a gap `bar.md` accepts as a limit is a note.
- **Moved criteria:** a criterion `previous.md` lists as moved by a split isn't unmet here: a finding on it is a note.
- **Lines already reviewed** (from the second review): a finding that would otherwise block, on lines unchanged since a review that covered them (in the change or in what it reached), is marked a ticket to fix it, unless it is a safety breach, a security problem the change adds, loses data, leaves an acceptance criterion unmet, leaves new behaviour untested, or is something the change breaks elsewhere: those still block, whichever review finds them.

**From the second review,** a round or a pass, review `since.patch` and what it reaches: the code it calls and the code that calls it, read in full in the repo. Read `diff.patch`, the whole change, for context. Everything in `since.patch` follows the rule as in a first review, and so do the lines it reaches that no earlier review covered. Check each fix `previous.md` lists, and, as the Correctness reviewer, report each failure it lists under "Failures" as a finding, marked as any other, the failing command and its output as the reproducer. With no `since.patch`, the whole change is new to this review. An empty one still asks for a look: check the change's lines in `diff.patch` against the base, for something it breaks.

**Security.** A security problem the change adds: mark it as any other finding, with `security: change` and its area, a word or two such as "sign-in". A security or safety problem in code already on the base branch: `security: main`, with its area. Give its details (where, the reproducer) in your report, never in a part's name: the public records show only the area.

**Contests.** `previous.md` lists, under "Contests to rule on", the last review's findings marked blocks that were contested, each with its written reason. Only a finding marked blocks is contested. The Correctness reviewer rules on each: **kept** (the finding stands: re-enter it as a finding of this review, marked blocks even on lines already reviewed, flagged kept (`contested` in the findings file), with its reproducer, its part, and its `security` and area as before) or **overturned** (it counts for nothing: leave it out). Other reviewers don't rule. A kept finding is fixed, never contested again. Never change a mark yourself to settle a contest: rule on it.

**How to report.** For each finding:
- **Mark:** blocks, ticket or note;
- **Severity:** critical, important or minor;
- **Part:** its name;
- **Where:** file and line, or the criterion or rule;
- **Reproducer:** for a finding marked blocks, a security problem the change adds marked a ticket, or a ticket with the floor `data` or `test` (above);
- **Covered:** yes when the bar's fail-closed form covers the part, else no;
- **Security:** none, change or main, with its area;
- **Floor:** for a finding marked ticket, `security`, `safety`, `data` or `test`, or `reuse` or `late` (**The floor**);
- **Known:** yes for a note below the floor, for "Known defects", else no;
- **Kept:** yes for a finding re-entered after its contest was kept, else no;
- **The fix:** one line.

Then, from the Correctness reviewer, each contest's ruling: its number in `previous.md`, kept or overturned, and why. Say plainly when you found nothing.
