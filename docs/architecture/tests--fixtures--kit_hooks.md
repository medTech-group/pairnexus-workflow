Covers: tests/fixtures/kit_hooks/**

Interface: `commands.json`, read as JSON by `tests/test_vendor_project_hooks.py`: a list of `{"command", "events", "first_release"}`, oldest first; it is written by running `python3 tests/fixtures/kit_hooks/gather.py > tests/fixtures/kit_hooks/commands.json` in a checkout with the kit's full history and tags. Nothing else uses the folder.

# tests/fixtures/kit_hooks

Owns the list of every hook command a kit version wrote into a project's settings (#1056), and the script that gathers it. `gather.py` reads each commit that changed `scripts/` and every release tag through `git archive`, asks that commit's `workflow.vendor` for the hooks it writes in a separate `python3 -I`, and prints each command with the events it was written on and the first release that wrote it (`null` for one only a commit on the way to a release wrote). `vendor.KIT_COMMANDS` is this list by `vendor._command_hash`, and a test checks the two agree.

## Rules

- A new hook command is added to `commands.json` by running `gather.py` again, and an old one is never taken out: a project updating from any kit version has its old hooks replaced only while they are listed.
