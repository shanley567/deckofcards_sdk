# AI Prompts used for Project Creation

Please be aware claude was used primerily alongside co-pilot for git.
Testing and code creation will be developed using different chats to reduce hallucinations and bias.

---

## Prompt - Project Approach

What is the best approach for the following project?

## Response

The best approach is to treat this as three small, separable deliverables: 

* A thin SDK that wraps the API
* A Game app that contains the rules
* A logging layer that makes every action visible.

Keep the rules in the app and the HTTP details in the SDK. That separation is what will let you make live changes in the interview.

### Recommended Plan

Pick one language you can explain confidently under questioning. Python is a good default for this kind of task because it is readable and needs little boilerplate. Use only the standard library plus `requests` and `pytest`.

### 1. Build the SDK First

The API is simple, so the SDK should be small and well-tested. Cover these operations:

- Create and shuffle a deck (`/api/deck/new/shuffle/?deck_count=1`)
- Draw cards from the deck (`/api/deck/{deck_id}/draw/?count=1`)
- Add cards to a named pile (`/api/deck/{deck_id}/pile/{pile}/add/?cards=...`)
- Draw from a named pile (`/api/deck/{deck_id}/pile/{pile}/draw/`)
- List a pile's contents (`/api/deck/{deck_id}/pile/{pile}/list/`)

Check these paths against the official documentation before you rely on them. 

Wrap responses in typed objects (a `Card` dataclass with `code`, `value`, `suit`, plus a `Deck` or `Pile` type)
Raise a custom exception when `success` is false, and add a simple retry for network errors.
Mock HTTP in tests so you can demonstrate the SDK without hitting the network.

### 2. Keep the Game Rules Separate

The API has no concept of face-up or face-down cards, and it does not know about kings. Both belong in your application. Track orientation in your own model, for example a `PlacedCard` with a `face_up` flag and a pile name.

Define the rules explicitly and write them down in the README:

- **Top card** of a pile is the last card placed on it. **Bottom card** is the first.
- A King starts a new discard pile and is the first card in that pile. The previous pile is left as it is.
- The game ends when the draw pile is empty. Decide and document what happens to a King drawn as the final card.
- Count the cards in each pile, including the King that started it.

### 3. Make the Rules Pluggable

This is what makes the "make some ad hoc changes" part of the demo easy. Model each rule as a small object or function that receives the current game state and a drawn card, then returns the pile action to take. For example, the standard King rule is one strategy. A new rule such as "a Queen also starts a new pile" should be a few lines of code, not a restructuring of the loop.

### 4. Logging and Transparency

Log each transaction with a timestamp, the card, the source and destination pile, and the resulting pile sizes. Use Python's `logging` module with a consistent format, and optionally write a JSON Lines file. This is also an easy way to show the reviewers what happened when the game ran, which the brief specifically asks for.

### 5. Prompt Log

Keep a `PROMPTS.md` file from the start and record each prompt, the model's output summary, what you accepted or changed, and why. Interviewers will ask about your decisions, so note the reasoning, not just the prompt text. Be honest about what the AI wrote and what you verified or rewrote.

### Suggested Repo Layout

| Path           | Purpose                                             |
| -------------- | --------------------------------------------------- |
| `sdk/`       | Deck of Cards client, models, exceptions, and tests |
| `app/`       | Game loop, rules, and CLI entry point               |
| `README.md`  | How to run, rule definitions, design decisions      |
| `PROMPTS.md` | Prompt log with decisions and reasoning             |

### Making It Stand Out

- Add a `--seed`-style option or a replay mode that reruns a game from its log.
- Include a summary report at the end, with a per-pile table of top card, bottom card, and count.
- Add tests for the rules, not just the SDK. A King-rule test with a known sequence is a strong demonstration.
- Make the rules configurable from a file so you can change them live.

### Interview Preparation

Be ready to explain why you chose the SDK boundary where you did, how you handled API failures, why the rules are separate, and what you would change for production (for example, caching the deck, or handling rate limits). Practise one live change end to end, such as adding a new rule, so it takes you a few minutes rather than fifteen.

Which language are you planning to use? If you tell me, I can suggest a folder structure and the core SDK interface for it.

## Prompt - Detailed Roadmap

Give the step by step detailed view on how to create this project that can be easily followed.
Do not include code yet, this should just be a detailed project roadmap.

## Response

This roadmap takes the project from an empty folder to a finished, demo-ready repo. Work through the phases in order, because each one gives you something to test in the next.

### Phase 1: Set Up the Environment

1. Choose your language and version. Python 3.11 or later is a sensible default.
2. Install your tooling: a code editor, Git, and a virtual environment tool. Confirm that you can run a trivial script.
3. Create a Git repository locally with a `main` branch. Add a `.gitignore` for your language, including virtual environments and any log output folders.
4. Create the top-level folder structure: `sdk/`, `app/`, `docs/`, and a placeholder `README.md`.
5. Create `PROMPTS.md` now and add an entry for each AI prompt as you go, so the record is never reconstructed from memory.
6. Make your first commit with the empty structure.

### Phase 2: Explore the API Manually

Before writing anything, understand the API by hand.

1. Open the Deck of Cards documentation in a browser.
2. Create a new shuffled deck and note the deck identifier it returns.
3. Draw a single card and examine the response fields, especially the card code, value, suit, and remaining count.
4. Create a named pile, add cards to it, list its contents, and draw from it. Note whether the pile preserves order.
5. Test what happens when you draw from an empty deck or pile, and what the error or response looks like.
6. Write down your findings in `docs/api-notes.md`. Include the endpoints you will use, the response shapes, and the edge cases.

Key point to record: the API has no concept of face-up or face-down cards, and no concept of a King starting a new pile. Your application must model both.

### Phase 3: Design the Rules Before Coding

Write `docs/rules.md` in plain language so the behaviour is fixed before you implement it.

1. Define the starting state: one shuffled deck, no piles, and a draw pile equal to the full deck.
2. Define the core loop: draw the top card, then place it face down on the current discard pile.
3. Define the King rule: when a King is drawn, it starts a new discard pile and becomes that pile's first card. The previous pile stays as it is.
4. Define the end condition: the game stops when the draw pile is empty. Decide what happens if the final card is a King.
5. Define the reporting terms: the top card is the most recently placed card on a pile, and the bottom card is the first card placed on it. Count includes the King that started the pile.
6. Define the logging format: what fields each transaction records, such as timestamp, action, card, source pile, destination pile, and resulting sizes.
7. List edge cases and your decision for each, for example an empty deck at start, a single King, or several Kings in a row.

### Phase 4: Build the SDK

Build the SDK as a self-contained component with no game logic in it.

1. Define the public interface first: create deck, draw cards, add to pile, draw from pile, and list pile. Write the names and signatures in your notes before implementing.
2. Define the data models: a card representation with code, value, and suit, and a result type for draw and pile operations.
3. Define the error model: a base SDK error, plus specific errors for failed responses, network failures, and invalid input.
4. Implement the HTTP layer: a single place that builds URLs, sends requests, checks for success, and converts responses into your models. Add a timeout and a limited retry for transient network errors.
5. Implement each operation as a thin method over the HTTP layer.
6. Write unit tests with mocked HTTP responses. Cover a successful draw, a failed response, a network timeout, an empty pile, and the pile ordering behaviour.
7. Write `sdk/README.md` with installation, a short usage example, and a list of supported operations.
8. Commit in small steps, for example one commit per operation with its tests.

### Phase 5: Build the Game Application

The application contains the rules and uses the SDK for every API call.

1. Create a game state model that holds the draw pile name or identifier, the list of discard piles, and the current transaction count.
2. Create a discard pile model that tracks its cards in order, each card's face orientation, and its starting King.
3. Implement the rule interface. Each rule takes the current state and the drawn card, then returns the action to take. Implement the standard King rule as the first rule.
4. Implement the game loop: create and shuffle the deck, then repeatedly draw one card, apply the rule, place the card, log the transaction, and check the end condition.
5. Implement the top and bottom card lookup and the card count for each pile.
6. Implement the final report: for each pile, show the top card, bottom card, and count, in a clear table in the terminal.
7. Add a command-line entry point that runs a game and prints the report. Keep arguments minimal for the demo.

### Phase 6: Add Logging and Transparency

1. Set up structured logging with a consistent format for each transaction.
2. Optionally write the same records to a JSON Lines file so you can inspect or replay a game afterwards.
3. Make sure the log captures enough detail that someone reading it can reconstruct the game without seeing the code.

### Phase 7: Test the Rules

1. Write tests for the King rule using a fixed, known sequence of cards rather than a random shuffle. This is the most valuable test in the project.
2. Test the end condition, including a King as the final card.
3. Test the report calculations for top card, bottom card, and count.
4. Test the logging output for one short game.
5. Run the full test suite and fix any failures before continuing.

### Phase 8: Make the Solution Stand Out

Choose a small number of enhancements and finish them properly rather than adding many half-done ones.

1. Make the rules configurable, so new rules can be added or switched on without changing the game loop.
2. Add a replay option that reruns a game from its log file.
3. Add a summary that shows total transactions, number of piles, and the longest pile.
4. Consider a simple option to run a game with a fixed seed or a pre-set sequence for repeatable demos.

### Phase 9: Prepare for Ad Hoc Changes

1. Identify one or two rules you could add live, such as "a Queen also starts a new pile" or "an Ace ends the game".
2. Practise adding each one end to end, including a test, timing yourself.
3. Keep the rule interface simple enough that a new rule is a small, self-contained change.

### Phase 10: Documentation and Final Review

1. Write the main `README.md` with the project purpose, setup steps, how to run the game, how to run the tests, and a link to the rules and API notes.
2. Finalise `docs/rules.md` and `docs/api-notes.md` so they match the implementation.
3. Review `PROMPTS.md` and make sure every prompt you used is recorded, with the decisions you made from each response.
4. Remove any leftover debugging code, unused files, and secrets.
5. Run everything from a clean clone to
6. confirm the setup steps work.

### Phase 11: Publish

1. Create a public repository on your Git hosting platform. If you prefer privacy, use a private repository and be ready to grant access when requested.
2. Push your local `main` branch and confirm that the README renders correctly.
3. Check that the repo contains the SDK, the app, the documentation, and the prompt log.
4. Send the repository link as requested.

### Phase 12: Interview Preparation

1. Rehearse a full demo: setup, run the game, read the report, and show the log.
2. Prepare to explain your SDK boundary, your error handling, how the rules are separated, and how you tested the King rule.
3. Prepare to discuss what you would change for production, such as caching, rate limiting, and stronger validation.
4. Be ready to talk through your prompt log and where you accepted, changed, or rejected AI suggestions.

## Prompt - Workflows
Cefore continuing to phase 4, help me enable a workflow that runs on code pull requests , and need to pass before they can be merged to main.
Give the workflow code and also explain how to enable the most production worthy settings in git.

## Response
Add the workflow below as .github/workflows/ci.yml. Then make its aggregate job, All checks, a required status check on main. Merging is blocked until lint and tests pass on every pull request.

Branch protection for main
Go to Settings → Rules → Rulesets → New branch ruleset. Set the target to the default branch (main), set enforcement to Active, and enable the rules below. A ruleset is preferable to the older branch protection page because it can be exported and reviewed as code.

Rule	Setting	Why it matters
Restrict deletions	On	Stops anyone deleting main.
Require linear history	On	Keeps history readable and makes reverts simple. Pair it with squash merges.
Require a pull request before merging	On	No direct pushes to main, even from maintainers.
Required approvals	1	A second person reviews each change. See the note below if you work alone.
Dismiss stale approvals on new commits	On	An approval only covers the code that was reviewed.
Require approval of the most recent push	On	The reviewer approves the final version, not an earlier one.
Require conversation resolution	On	Review comments must be addressed before merge.
Require status checks to pass	On, with All checks selected	Merge is blocked unless lint and every test job pass.
Require branches to be up to date	On	The PR is tested against the current main, which catches integration breaks.
Block force pushes	On	Protects history from being rewritten.
Require signed commits	Optional	Proves who authored each commit. Enable it if your team uses GPG or SSH signing.
Include administrators	On	The rules also apply to repository admins. Without this, admins can bypass the checks.
The All checks option only appears in the status check list after the workflow has run at least once. Open a pull request first, let the workflow finish, and then add the check to the ruleset.

If you work alone, GitHub does not let you approve your own pull request. Set required approvals to 0 for now. Keep the pull request requirement and the status checks, which still block broken code. Raise the approval count once someone else reviews your work.

Repository settings
Go to Settings and check the following.

General
Under Pull Requests, allow squash merging only, and turn off merge commits and rebase merging. This pairs with linear history.
Enable Automatically delete head branches so merged branches don't accumulate.
Actions
Under Actions → General → Workflow permissions, select Read repository contents permission. Each workflow then gets read-only access unless it asks for more.
Turn off Allow GitHub Actions to create and approve pull requests.
Under Fork pull request workflows, select Require approval for first-time contributors. Public repositories run workflows from forks, so this stops unknown code from running without a maintainer's approval.
Security
Enable Dependabot alerts and Dependabot security updates.
Enable Secret scanning and Push protection. Push protection blocks commits that contain credentials before they reach the remote.
Enable Private vulnerability reporting so people can report security issues without opening a public issue.
Before you rely on it
Confirm that requirements-dev.txt exists and includes pytest, ruff, and mypy. The workflow fails if it is missing.
Add a ruff configuration and a mypy configuration to pyproject.toml, or the lint and type steps will use defaults that may not match your code style.
Run the workflow once on a test branch to confirm it passes, then check that All checks appears in the ruleset's status check list.