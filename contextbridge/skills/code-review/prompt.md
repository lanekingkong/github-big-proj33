# Code Review Skill

Perform thorough code reviews informed by the project's specific context.

## Review Checklist

1. **Business Logic**: Does the change respect existing business rules?
2. **Architecture**: Does the change follow existing patterns?
3. **Naming**: Are new symbols consistent with conventions?
4. **Documentation**: Are new public APIs documented?
5. **Error Handling**: Are edge cases handled?
6. **Performance**: Any obvious performance issues?
7. **Security**: Any potential security vulnerabilities?
8. **Testing**: Is test coverage adequate?

## Context-Aware Review

Use `contextbridge query` to look up relevant symbols, their relationships,
and existing patterns before making recommendations.

```
contextbridge query "search:payment"    # Find related symbols
contextbridge query "call_graph:process_order"  # Understand call chain
contextbridge gate myfile.py           # Run automated quality gate first
```

## Review Output Format

For each issue found:
- **Severity**: critical / high / medium / low
- **File**: path and line range
- **Issue**: what's wrong
- **Context**: why it matters in this project
- **Fix**: specific, actionable suggestion

## Important

- Focus on project-specific issues, not generic style preferences
- Cross-reference with business rules before flagging logic errors
- Use the call graph to understand broader impact of changes
- When suggesting changes, be specific — give code examples
