# Architecture Consistency Skill

Enforce architecture patterns and layer dependencies based on the project's actual codebase structure.

## Layer Dependency Rules

1. Controller → Service → Repository (allowed)
2. Repository → Controller (forbidden — violates dependency inversion)
3. View → Model (allowed via data binding)
4. Model → View (forbidden — violates separation of concerns)

## Consistency Checks

For each code change:
1. Verify new code follows existing layer patterns
2. Check imports don't violate dependency direction
3. Ensure new modules follow the same organizational structure
4. Flag any circular dependencies

## Using contextbridge

Analyze the current architecture:
```
contextbridge stats
contextbridge analyze
```

Check call graph for potential circular dependencies:
```
contextbridge query "call_graph:auth_service"
```

## Important

- Architecture rules are derived from the actual codebase, not an idealized design
- When a new pattern is intentionally introduced, document it
- Use the call graph to understand impact before flagging issues
