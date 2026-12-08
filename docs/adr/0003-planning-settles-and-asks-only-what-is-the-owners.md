# Planning settles and asks only what is the owner's: a planning review blocks on six kinds of finding and ends, questions after the draft come in one batch, and a review files a ticket only above a floor

Planning asks the owner what is theirs to decide and decides the rest in the open. A planning review ends, and what it leaves open holds back only the tickets it names. A build review files a ticket for a problem outside its change only when the problem is serious.

The kit names no topic of any one project in these rules. What a project must never break comes from its own documents. A project's **safety rules** are the rules it marks as must-not-break: those its rule documents (the profile's `project.rules`) list under a heading that names safety, security or what must not break ("Safety rules", "Security", "Must not break"), and the sensitive-data and secrets sections of `profile.md`. They need not be about safety in the narrow sense. A rule about money, stored data, a public interface, approved wording or a legal duty is one when the project lists it there. A rule listed elsewhere is not one, however firmly it is written. A project that lists none gets the standard behaviour in every item below. Each planning review says which headings it took, or that it found none, so an owner sees when a rule they count on isn't listed. A breach of a safety rule is a safety problem. A safety problem is wider than the list: a reviewer still reports one that no listed rule names, as today.

**The planning review**

1. **Six kinds of finding block,** each quoting the lines it rests on:
   - an owner's answer dropped, changed in meaning, or made up (stated as theirs, or as settled where they left it open);
   - a wrong fact;
   - a contradiction, inside the document or with the project's written decisions and rules (its ADRs, glossary, architecture documents and rule documents);
   - a safety problem, a breach of one of the project's safety rules among them;
   - a plan that can't work as written;
   - the loss of a protection the system has today.

   The reviewer assigns the kind; the session that wrote the document never does. Every other finding is a note: wording, a citation, an edge case the plan works without.
2. **Round 1 reads the whole document; later rounds read what changed since the last round and what it cites.** A document gets at most three rounds, counted once for its whole life. (Three is the profile's `run.review_rounds` unless a project changed it, as today.) An edit after publishing gets one round on its change.
3. **A spec is published with its open blocking findings listed,** each naming the acceptance criteria it touches. A build ticket waits only when an open finding names one of its criteria, held as the breakdown check holds a ticket today. A finding that names no criterion holds all the spec's tickets. An open finding is closed by an edit to the spec that fixes it, once the edit's one round confirms it. When the question is the owner's (item 5), their answer comes first. The ticket is released then. "No clean review" stops being a warning on every ticket of a spec whose last round wasn't clean. The note stays for a spec whose current body no round has read: one never reviewed, or edited since.
4. **A spec that touches a safety rule is the exception.** The planning checker or a reviewer names the rule, and once named, the session can't take the naming back. Every round then also reads the whole document against the named rules. Its rounds go on until one has no blocking finding. After five rounds (or the profile's limit, when that is higher) the owner chooses: another round, publish with what is open, or stop. All its tickets wait until a round has no blocking finding or, once the owner has chosen to publish, until each open finding is closed as item 3 says.

**Questions**

5. **Once a draft exists, questions come in one batch.** A question that a check, a review or an edit raises after the draft is decided by the session and listed under "Decided for you", with what it rests on. Three kinds go to the owner instead:
   - one that contradicts words the owner typed;
   - one that touches a safety rule;
   - one that is the owner's to decide (item 6) and has no basis for a recommendation.

   They are asked together, once: for a spec, before it is published; for a breakdown, with the breakdown the owner is shown; for an edit, before it is saved. A spec under item 4 gets its batch with each round that raises one, since its next round needs the answers. The check or reviewer that raised a question says which kind it is. The session may add to the batch and never takes from it.

   A "Decided for you" line that replaces a recommendation the owner accepted names the answer it replaces. It stands unless the owner objects, as a fix listed in a check's comment does today. The next planning round reads each "Decided for you" line. The re-reads go, but for one: after the last round, the planning checker reads once what changed since it (the new "Decided for you" lines, and what the batch's answers changed) and asks nothing. What it finds wrong the session fixes and lists, marked open. The breakdown check runs before the owner sees the breakdown, and the session fixes what it finds, so the owner agrees once.
6. **The interview asks only what is the owner's.** That is a fact only the owner has, or a choice that is open, a matter of judgement, and reaches beyond the code. Open: nothing already settles it. Judgement: two reasonable owners could choose differently. It reaches beyond the code when it does one of these:
   - it changes what the project does or promises for whoever relies on it;
   - it commits something outside the code (money, a licence or legal position, a deadline, a public statement);
   - it is costly to reverse (stored data, a published interface or release, a service the project will depend on);
   - it touches a safety rule;
   - the owner asked to be asked about it, in the conversation or on the project's list of things to always ask about.

   A choice that will come up case after case is asked once, at the start, as a principle ("when it can't be sure, which way does it fail?") and applied to every case. The session decides everything else and lists it under "Decided for you" with its reason, as a quick ticket does. The check before each round reads that list too.

**Tickets a build review files**

7. **A floor.** A defect outside the change becomes a ticket only when it is one of: a security or safety problem, lost or exposed data, or a broken or flaky test or required check. It needs a reproducer, except a security or safety problem (below). The reviewer places a finding against the floor, never the session. Anything lesser is a row in the pull request's findings table and a comment on the project's one "Known defects" issue. Four things don't change:
   - a security or safety problem already on the base branch goes to the owner as ADR 0001 says, with or without a reproducer, and its details never go on "Known defects";
   - a ticket above the floor for a protected path is an owner task, as ADR 0001 says;
   - a part split out of the change stays a ticket, as ADR 0002 says;
   - a copy of logic the reuse rule lets through still gets its ticket to merge the copies.

   A pull request that builds a ticket a review filed starts no chain. It files only split-out parts, the reuse rule's ticket, and the `ready-for-human` ticket for a security or safety problem. Its other findings that ADR 0001 or ADR 0002 would send to a ticket go on "Known defects".
8. **The kit's own backlog** of tickets its reviews filed is marked once against the floor.

**Keeping it in check**

9. **Each spec reports what planning cost the owner,** worked out by the CLI from the posts: questions asked in the interview and after the draft, minutes from the first question to the spec, review rounds and size. It also counts what went wrong later: "Decided for you" lines reversed, builds stopped by a defect in the spec, and tickets that correct built work.
10. **A test fails when the words a session reads on a path go up.** Each path has a ceiling, set to its count on the day the test merges. Raising one is a change to the test that its pull request explains. The guided start is later split by path, so a session reads only the path it takes.
11. **A spec's citations of answers go in one index at its end,** not in its sentences.

We decided this because the owner and other users found planning too long and repetitive, and the record agrees. It is about 2,250 issues and pull requests and 9,900 comments from four projects built with the kit.

- The first interview stayed at about 21 answers. Once the checks were in place, 68% of a spec's answers came after it, from the checks, the planning review and edits.
- Where answers are tagged (two of the projects), the owner accepted the recommendation in about 98% of them. About half of the sampled questions were details the session could have decided.
- Of 569 planning-review records on 28 specs, none of any spec's first four rounds was clean, and no more than 17% were clean after fifty. Every round read a different body. About 82% of the late findings sampled were about text added after the review began.
- Tickets built from a spec whose last round was clean went no better than those built from one that wasn't. The six builds that stopped on a spec's defect were all on a spec whose last round was clean.
- Reviews filed 45% of all build tickets. In the kit's own repository, chains of a fix reviewed into another fix ran ten deep.
- The kit's skills grew from 51,000 to 88,000 words in 18 days.
- Build reviews under ADR 0002 do settle (a mean of 3.4 reviews a pull request, from 6.1), so its reproducer rule stays as it is.

Three reviews of the first draft of this decision changed it. Specs under safety rules still had real problems found in late rounds, so item 4 keeps their rounds going. The owner accepted nearly every recommendation, some of them later replaced, so the owner is not the check: a reviewer or the checker reads each "Decided for you" line. An owner's list of review-filed tickets to sort would have run from 59 to 229 a week, so the floor is a rule.

## Considered Options

- **Every finding blocks a planning round, until one is clean** (the rule before this, which ADR 0001 and ADR 0002 left in place): rounds didn't end, and "clean" didn't tell a good spec from a bad one.
- **Two rounds for every spec:** rejected. In specs under safety rules, rounds after the second still found real problems.
- **Every firmly written rule counts as a safety rule:** rejected. Most of a project's rules are written as "never" or "always", so most specs would fall under item 4. A project chooses by where it lists a rule.
- **A count of questions the interview may not pass, or a size a spec may not pass:** rejected. Fewer questions and item 9's counts do the same with no new rule, and a size limit invites splitting a spec to get round it.
- **Review-filed tickets wait for the owner to sort them:** rejected, as ADR 0001 rejected a pile of issues to sort.
- **A cap on build reviews:** rejected. ADR 0002's rule already brings them to an end, and a cap would cut off the pull requests whose late reviews still find problems.
- **Stricter planning by area:** rejected. A spec has no files yet, so it has no area; item 4 goes by the rule a spec touches.
- **Every rule stated in one file, with skills pointing to it:** rejected. `CONTRIBUTING.md` keeps a skill's instructions where they act.

## Consequences

- This changes ADR 0001 in three places. Planning reviews no longer count every finding (#363 asked for this). The breakdown check loses its re-read and its round of questions to the owner. A defect outside the change no longer always becomes a ready build ticket: a lesser one goes on the "Known defects" issue, and in a pull request that builds a review-filed ticket so does lost or exposed data, or a broken or flaky test or required check, when it is not a security or safety problem.
- It changes ADR 0002 in two places. Its last word on planning reviews, that they keep counting every finding, goes. In a pull request that builds a review-filed ticket, a finding that ADR 0002 would send to a ticket (one on lines already reviewed) goes on "Known defects".
- In the rule for build reviewers, item 7 changes what a "ticket to fix it" mark is given for and what it leads to. The reproducer rule for blocking findings, what blocks, the build-review loop, the merge rule, studies and posting each round's answers word for word stay as they are. So does the flow's `workflow:infra` ticket for a flaky required check, which is not a review's ticket.
- It takes back parts of what spec #436 built (#433 was its item): the re-reads but the last, and the rounds of questions sent after a draft by the planning review and the breakdown check. The check before each round stays. So does the end check, which runs and asks before the draft is written.
- It arrives with a project's kit update. Its one new setting, the list of things to always ask about, is empty unless a project fills it. A project that already lists safety rules under such a heading has them count from the first day, with nothing to add.
- Across the update: planning that is open follows the new rule from its next round, and a draft's earlier rounds count toward its three. Records posted before the update keep their own result. A spec or a draft whose last round under the old rule wasn't clean gets one whole-document round under the new rule, which doesn't count toward its three. A published spec keeps its "no clean review" note until then.
- Items 1 to 4, 7 and 10's test come first, filed as build tickets, which get a build review: the planning review they change would otherwise review them. Items 5, 6 and 9 are then planned under items 1 to 4, which is their first use. The split of the guided start and item 11 come last.
- The kit's terms ("safety rules", "Known defects", the floor) go into `docs/glossary.md` with the tickets that put them in front of a person, which make room for them under its limit.
- Open specs #682, #505 and #412, and tickets #388, #745, #748 and #750, are re-scoped against this before their remaining tickets are built.
- Two items are proved in use. For item 4, a project's first three specs under a safety rule also get one whole-document round under the old rule; anything it catches that the new rounds missed widens item 4, by a change to this record. For item 6, the kit's examples and tests come from several kinds of project (a library, a command-line tool, a data pipeline, a game). When more than one in ten "Decided for you" lines is later reversed, what the interview asks is widened by a change to this record.
- Not covered: a build that stops because an experiment misses its target, which no review of a spec catches; and people new to building, for whom the record holds nothing.
