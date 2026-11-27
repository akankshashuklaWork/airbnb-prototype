# Team ruleset: how to start, work and resume

One page for P1 to P5. Read it once when you join, and re-read part 3 every time you come back to the project after a break.
The longer rules live in `CLAUDE.md`; this page is the practical routine.

## 1. Join (first time only, about 2 hours)

### 1.1 Access
1. Accept the GitHub invitation to the private repo `akankshashuklaWork/airbnb-prototype`.
2. Make sure your git identity is your own and matches your GitHub account:
   ```bash
   git config user.name  "<your name>"
   git config user.email "<the email on your GitHub account>"
   ```

### 1.2 Machine
- Docker Desktop with **at least 16 GB** of memory, Python 3.12, `uv`, Node 20 or newer.
- Check what already uses ports 3306, 6379, 27017 and 9092. This project uses 3307 (MySQL) and 6380 (Redis) by default;
  change them in `.env` if they clash on your machine.

### 1.3 Clone and prove your setup works
```bash
git clone https://github.com/akankshashuklaWork/airbnb-prototype.git
cd airbnb-prototype
cp .env.example .env
make venv && make up && make topics
make test && make smoke
```
You are ready when `make test` passes (105 tests at the time of writing) and `make smoke` reports every check passed.
If not, stop and ask in the team chat before changing code.

### 1.4 Read, in this order
1. `CLAUDE.md` — the working agreements.
2. `docs/architecture.md` — start with "ten ideas to understand first".
3. The three frozen contracts: `docs/api-specification.md`, `docs/kafka-event-contracts.md`, `docs/database-design.md`.
4. Your own stories in `docs/user-stories.md` and your row in `docs/project-progress.md`.
5. If you build UI: `docs/ui-spec.md` (design tokens, page brief protocol, accessibility gate).

## 2. Work (the loop for every slice)

1. **Pick** one slice from `docs/project-progress.md` that is yours and whose dependencies are done (or stubbed).
2. **Write a short concept brief** (what, why, what you rejected). For a UI page, write its page brief in `docs/ui-pages/` first.
3. **Branch** from an up-to-date `main`: `feature/<slice>-<topic>`, for example `feature/s1-profiles-signup`.
   - **The slice number comes from the slice table in `docs/project-progress.md` (S1 to S16), never from a story number.**
     Story numbers (US-03) go in the PR title and in evidence file names. A branch called `s3-...` must be search work,
     not US-03. Use the story-to-slice table in the tracker if you are unsure.
   - **Always branch from `main` and open the PR against `main`.** Never branch from another feature branch and never
     point a PR at another feature branch (no stacked PRs): a PR merged into a feature branch is marked "merged" on
     GitHub but its code never reaches `main`. If your work depends on an unmerged PR, wait for it to land or build
     against a stub.
4. **Build a thin vertical path first** (database, API, event, UI stub), then widen it.
   - New service: copy `services/_template/`. It already gives you the standard error body, `X-Trace-Id`, `/health` and `/ready`.
   - Service layers: `api/` (routes), `models/` (validation), `domain/` (rules), `repository/` (data access), `events/` (Kafka).
5. **Test**: unit tests, then an integration test against the real containers. `make lint` and `make test` must pass.
6. **Save evidence** under `docs/evidence/<slice>/` (real command output, real logs). Never invent numbers, offsets or screenshots.
7. **Update docs** if you touched an API, event or table (see "Contracts" below).
8. **Open a small PR** (under 400 lines) using the PR template. One reviewer. Squash merge once CI is green.
9. **Update your row** in `docs/project-progress.md`: status, evidence path, and what is not yet verified.
10. **Be ready to explain it**: you must be able to answer the slice's "defend it" card without notes.

## 3. Resume (every time you sit down after a break)

Do this in order. It takes about ten minutes and prevents most "it worked yesterday" problems.

1. **Sync**
   ```bash
   git checkout main && git pull
   git log --oneline -10          # what changed while you were away
   ```
2. **Read what moved**: the top of `docs/project-progress.md`, and any changed file under `docs/` (contracts especially).
3. **Rebase your branch** if you have one in progress: `git checkout feature/<your-branch> && git rebase main`.
4. **Start the stack**: `make up`. If a container is unhealthy, `make down && make up` (data is kept). Use `make wipe` only
   when you truly want to delete all local data.
5. **Prove the baseline**: `make test`. If it fails on a clean `main`, tell the team before you debug it alone.
6. **Find your place**: open your slice row, your last PR and your last evidence file. Write down the next single step
   before you start coding.

### Resuming with Claude Code
Claude Code does not remember earlier sessions by itself, so give it the starting point every time:
- Say: "Read `CLAUDE.md` and `docs/project-progress.md`, then tell me where slice <X> stands."
- Ask it to run `git status` and `git log --oneline -10` first, and to show you the plan before it edits.
- Ask it to explain anything you do not understand. You own the code, so read each diff before you commit.
- Never accept "done" without the test output and the evidence file.

## 4. Rules that are never bent

### Git
- Never push to `main`. Work on `feature/<slice>-<topic>` branches; `main` is protected and merges go through a PR.
- No force-push to shared branches.
- No stacked PRs: every PR targets `main` (see part 2, step 3). Before you say "done", check the PR page: it must read "into `main`".
- Plain commit messages. **No Claude or other AI attribution** in commits, PR descriptions or pushes (no
  `Co-Authored-By` trailer, no "Generated with" footer).
- Never edit git config on someone else's behalf. Commit under your own identity.
- Never commit secrets. `.env` stays local; `.env.example` holds placeholders only.

### Contracts (frozen)
`docs/api-specification.md`, `docs/kafka-event-contracts.md`, `docs/database-design.md` and `shared/event-contracts/`.
- Change one only by PR, and tell all five owners the same day.
- Professor endpoint names are kept exactly as written.
- `shared/platform` and `shared/event-contracts` change only by a PR that P3 reviews.
- Database migrations use your prefix so numbers never collide: `V010__` P1, `V020__` P2, `V030__` P3. P4 and P5 agree a
  prefix with the team before adding their first migration.

### Kafka
- Every message uses the shared envelope. Validate before publish and again after consume.
- Consumers are idempotent. Commit offsets only after the message is handled.
- Poison messages go to `<topic>.dlq`. Agents never call each other over HTTP; they talk through Kafka.

### Evidence
- A feature is not done until its test ran and the output is saved under `docs/evidence/<slice>/`.
- If something is not verified, say so plainly in the PR and in the tracker.

### Frontend
- The project is called **Airbnb Prototype**, plain text only, with the unaffiliated disclaimer.
- No Airbnb logo, typeface, photos, copy or brand assets. Use our own icon, Lucide icons and generated images.
- Use the shared components and tokens. Never hard-code colours or sizes.
- Accessibility is a release gate: labelled controls, 44 px touch targets, keyboard use, and the axe test passing.

## 5. When you are stuck or blocked
- Stuck for more than 30 minutes on setup or a contract question: ask the team chat. Do not work around it silently.
- Blocked on another owner's slice: build against a stub, note the stub in your PR, and replace it when theirs lands.
- Found a bug in someone else's slice or in shared code: open an issue or message the owner. Do not fix it in your own PR.
- Behind schedule: say so on the day you notice. The cut order is agreed in `docs/stage-1-requirements-analysis.md`.

## 6. Key dates
- Day 4 velocity re-estimate: owners re-estimate their remaining work from real progress.
- Feature freeze: Mon 2026-11-23, noon.
- Demo: Mon 2026-11-30 (moved from Wed 2026-11-25).

## 7. Pull request checklist (short form)
- [ ] Branch is `feature/<slice>-<topic>` (slice from the tracker table) and up to date with `main`
- [ ] The PR targets `main`, not another feature branch
- [ ] Under 400 lines, one concern
- [ ] `make lint` and `make test` pass
- [ ] Integration test run against the real containers
- [ ] Evidence saved under `docs/evidence/<slice>/`
- [ ] Docs and contracts updated (and owners told, if a contract changed)
- [ ] No secrets, no AI attribution
- [ ] `docs/project-progress.md` row updated
- [ ] I can explain every file in this PR
