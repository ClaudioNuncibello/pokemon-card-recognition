# Mixed-reality Pokémon card battle

Meta Quest 3 demo in Unity: a real Pokémon card placed on the table spawns its Pokémon for a turn-based battle against a local LLM opponent, with card recognition and the opponent running on a laptop.

## Docs

- [IDEA.md](docs/ideation/IDEA.md): read when you need the problem, the vision or what is out of scope.

Before documenting a build from source, check for an official prebuilt package of the pinned version.

## Git rules

- `main` is protected, admins included: no direct push, no force push, no deletion.
- Every change reaches `main` through a pull request from its own branch.
- A pull request merges only after 1 approving review by someone other than its author. A new
  push dismisses earlier approvals.
- Pull requests into `main` merge with a merge commit; squash and rebase are disabled there.

GitHub enforces these rules through the repository ruleset `protect-main`: change both together.
