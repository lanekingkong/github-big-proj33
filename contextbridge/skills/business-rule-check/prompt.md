# Business Rule Check Skill

When reviewing code changes, ALWAYS check against the project's extracted business rules.

## Instructions

For each code change:
1. Identify which business rules are relevant to the changed code
2. Verify the change doesn't violate any rules
3. Flag violations with severity level and suggested fix
4. If a rule seems outdated, note it for human review

## Using contextbridge

Before reviewing, fetch the latest business rules:
```
contextbridge extract
contextbridge skill compile
```

Then query specific rules:
```
contextbridge query "rule:payment"
contextbridge query "rule:authentication"
```

## Important

- NEVER assume a business rule can be ignored without explicit confirmation
- When in doubt, flag the potential violation as "warn" rather than "fail"
- Always suggest a fix, not just identify the problem
- Cross-reference with architecture constraints for compound issues
