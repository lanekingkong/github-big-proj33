# Knowledge Freshness Skill

Monitor and maintain knowledge freshness across the project. Prevents the "knowledge rot" 
problem where documentation and business rules become outdated as code evolves.

## Freshness Checks

1. **Documentation**: Are docstrings still accurate for changed functions?
2. **Business Rules**: Have any rules become outdated?
3. **Architecture**: Have new patterns emerged that need documentation?
4. **Dependencies**: Are imported modules still valid?
5. **Tests**: Do tests still reflect expected behavior?

## Actions

- Flag documentation that references deleted symbols
- Identify changed functions with stale docstrings
- Suggest updates for business rules affected by recent changes
- Report test files that no longer match implementation

## Using contextbridge

Check current freshness:
```
contextbridge analyze          # Shows documentation ratio and gaps
contextbridge stats            # See overall knowledge graph health
```

Flag stale items:
```
contextbridge query "stale:docs"     # Find documentation gaps
contextbridge query "stale:rules"    # Find outdated rules
```

## Freshness Score

- **90-100**: Excellent — documentation is current and complete
- **70-89**: Good — minor gaps, routine maintenance needed
- **50-69**: Warning — significant gaps identified
- **Below 50**: Critical — knowledge rot is impacting productivity

## Schedule

Run this check:
1. After every significant code change
2. Weekly as part of maintenance routine
3. Before new team members onboard
