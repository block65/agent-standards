default: typecheck lint fmt-check test dead-code

# The engine lays the types tsconfig.json extends when it first loads the
# plugin from this folder (claude --plugin-dir .)
typecheck:
    pnpm exec tsc -p .

lint *ARGS:
    pnpm exec oxlint --deny-warnings {{ ARGS }}

fmt:
    pnpm exec oxfmt

fmt-check:
    pnpm exec oxfmt --check

test:
    claude plugin test .
    claude plugin validate .
    node --test evals/grader/plugin.spec.ts

dead-code:
    pnpm exec fallow

# Scores whether agents follow the standards; costs model usage, so not in default
eval *ARGS:
    node evals/run.ts {{ ARGS }}

# Scores whether each skill fires on the requests it serves and stays out of the
# rest. Runs from a copy, since `claude plugin eval` fails with E2BIG beside node_modules
eval-skills *ARGS:
    #!/usr/bin/env bash
    set -euo pipefail
    out="$PWD/evals/.results/skills"
    copy=$(mktemp -d)
    trap 'rm -rf "$copy"' EXIT
    git ls-files -z --cached --others --exclude-standard | tar -c --null -T - | tar -x -C "$copy"
    cd "$copy"
    claude plugin eval . --model claude-opus-5-6 --ablation none --tag trigger --no-publish --output-dir "$out" {{ ARGS }}
