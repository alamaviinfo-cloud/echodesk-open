# Contributing

Thank you for helping. You do not need to write code: translations, clearer texts and experience from the field are just as useful.

## One rule above all

**Never share real personal data.** That covers issues, tests, screenshots, logs and sample forms. Invent names, and use `example.org` for e-mail addresses. If real data slips in, tell us at once. Deleting a comment is not enough, because copies remain.

## Reporting a bug or an idea

Tell us what you were trying to do, what happened and what you expected. For an idea, describe the situation in the field first and the solution second.

Security problems go through [`SECURITY.md`](SECURITY.md), not through issues. Everyone who takes part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Sending a change

1. For anything larger than a small fix, open an issue first so we can agree on the approach.
2. Create a branch and keep the change to one topic.
3. Run the checks:

   ```bash
   cd backend && uv run ruff check . && uv run pytest -n auto
   ```

4. Open a pull request that says what changes for the user and how you tested it.

## What we look for

- **Access:** every new route checks the permission and the organisation, with a test for both.
- **Child data:** a new field gets a sensitivity level. If you are unsure, choose the stricter one.
- **AI:** the model may suggest, but a person approves. Text from a page or a model is untrusted input.
- **Language:** new texts are added in English, Turkish and Arabic. Mark a translation you are unsure of.

## Using AI tools

You may use AI tools to write code. You are still responsible for understanding, testing and having the right to submit it. Do not paste real records into them.

By contributing, you agree that your work is released under the [MIT licence](LICENSE).
