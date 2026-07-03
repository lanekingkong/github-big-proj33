"""Business rule and architecture constraint extractor.

Scans code for implicit business rules, domain logic, validation patterns,
naming conventions, and architectural constraints that AI coding tools
need to understand to produce correct code.

Extraction strategies:
- Decorator/annotation scanning: @transactional, @retry, @validate, etc.
- Comment pattern matching: "MUST", "IMPORTANT", "NOTE", "WARNING", "FIXME"
- Configuration file analysis: database schemas, API specs, validation rules
- Heuristic code pattern analysis: specific table names, magic numbers, etc.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Optional


class RuleSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class RuleType(str, Enum):
    BUSINESS_RULE = "business_rule"
    DATA_VALIDATION = "data_validation"
    NAMING_CONVENTION = "naming_convention"
    ARCHITECTURE_DECISION = "architecture_decision"
    ERROR_HANDLING = "error_handling"
    SECURITY_CONSTRAINT = "security_constraint"
    PERFORMANCE_NOTE = "performance_note"
    DEPRECATION = "deprecation"


@dataclass
class BusinessRule:
    id: str
    rule_type: RuleType
    description: str
    severity: RuleSeverity = RuleSeverity.INFO
    source: Optional[str] = None
    symbol_name: Optional[str] = None
    file_path: Optional[str] = None
    confidence: float = 0.5
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "type": self.rule_type.value,
            "description": self.description, "severity": self.severity.value,
            "source": self.source, "symbol": self.symbol_name,
            "file": self.file_path, "confidence": self.confidence,
        }


@dataclass
class ArchitectureConstraint:
    name: str
    constraint_type: str
    description: str
    layer_from: Optional[str] = None
    layer_to: Optional[str] = None
    allowed: bool = False
    enforced: bool = True


# ── Extraction Patterns ─────────────────────────────────────────────

COMMENT_KEYWORDS = {
    "MUST": RuleSeverity.CRITICAL,
    "REQUIRED": RuleSeverity.CRITICAL,
    "CRITICAL": RuleSeverity.CRITICAL,
    "IMPORTANT": RuleSeverity.HIGH,
    "WARNING": RuleSeverity.HIGH,
    "NOTE": RuleSeverity.MEDIUM,
    "FIXME": RuleSeverity.MEDIUM,
    "TODO": RuleSeverity.LOW,
    "HACK": RuleSeverity.LOW,
    "DEPRECATED": RuleSeverity.MEDIUM,
    "WORKAROUND": RuleSeverity.MEDIUM,
    "ASSUMPTION": RuleSeverity.MEDIUM,
}

BUSINESS_PATTERNS: list[tuple[re.Pattern, RuleType]] = [
    (re.compile(r'(?:refund|退款).*?(?:三张表|three tables|多个表)', re.IGNORECASE), RuleType.BUSINESS_RULE),
    (re.compile(r'(?:发货|ship).*?(?:30天|30 days|人工|manual)', re.IGNORECASE), RuleType.BUSINESS_RULE),
    (re.compile(r'(?:金额|amount|price).*?(?:大于|超过|exceed|greater than)\s*(\d+)', re.IGNORECASE), RuleType.DATA_VALIDATION),
    (re.compile(r'(?:permission|权限|auth|认证).*?(?:check|校验|验证)', re.IGNORECASE), RuleType.SECURITY_CONSTRAINT),
    (re.compile(r'(?:never|禁止|不允许|forbidden|prohibited)\s+(?:call|调用|use|使用)', re.IGNORECASE), RuleType.ARCHITECTURE_DECISION),
    (re.compile(r'(?:性能|performance|slow|慢).*?(?:优化|optimize|cache|缓存)', re.IGNORECASE), RuleType.PERFORMANCE_NOTE),
    (re.compile(r'(?:deprecated|废弃|过时).*?(?:use|用|替代|replace)', re.IGNORECASE), RuleType.DEPRECATION),
    (re.compile(r'(?:always|always|始终|必须).*?(?:check|检查|验证|validate)', re.IGNORECASE), RuleType.BUSINESS_RULE),
]

DECORATOR_PATTERNS: dict[str, RuleType] = {
    "transactional": RuleType.BUSINESS_RULE,
    "retry": RuleType.ERROR_HANDLING,
    "validate": RuleType.DATA_VALIDATION,
    "authenticated": RuleType.SECURITY_CONSTRAINT,
    "authorize": RuleType.SECURITY_CONSTRAINT,
    "cache": RuleType.PERFORMANCE_NOTE,
    "deprecated": RuleType.DEPRECATION,
    "rate_limit": RuleType.PERFORMANCE_NOTE,
    "audit": RuleType.BUSINESS_RULE,
    "idempotent": RuleType.BUSINESS_RULE,
}

ARCHITECTURE_LAYERS = [
    ("controller", "service", True),
    ("service", "repository", True),
    ("repository", "controller", False),
    ("view", "model", True),
    ("model", "view", False),
    ("handler", "service", True),
    ("presentation", "domain", True),
    ("domain", "infrastructure", True),
    ("infrastructure", "presentation", False),
]


class ContextExtractor:
    """Extracts implicit business rules and architecture constraints from code.

    This is the key innovation of ContextBridge — it reads code the way a
    senior developer would, identifying the unwritten rules that AI tools
    routinely miss.
    """

    def __init__(self):
        self.rules: list[BusinessRule] = []
        self.constraints: list[ArchitectureConstraint] = []
        self._default_constraints()

    def _default_constraints(self) -> None:
        """Set up default architecture constraints (common sense defaults)."""
        for layer_from, layer_to, allowed in ARCHITECTURE_LAYERS:
            self.constraints.append(ArchitectureConstraint(
                name=f"{layer_from}_to_{layer_to}",
                constraint_type="layer_dependency",
                description=f"{layer_from} -> {layer_to} is {'allowed' if allowed else 'forbidden'}",
                layer_from=layer_from,
                layer_to=layer_to,
                allowed=allowed,
            ))

    def extract_from_file(self, file_path: Path) -> list[BusinessRule]:
        """Extract business rules from a single source file."""
        rules: list[BusinessRule] = []
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return rules

        rel_path = str(file_path)

        # Strategy 1: Scan comments for keyword markers
        rules.extend(self._extract_from_comments(content, rel_path))

        # Strategy 2: Scan for business logic patterns
        rules.extend(self._extract_from_patterns(content, rel_path))

        # Strategy 3: Scan decorators/annotations
        rules.extend(self._extract_from_decorators(content, rel_path))

        # Strategy 4: Scan for validation logic
        rules.extend(self._extract_validation_rules(content, rel_path))

        # Strategy 5: Extract naming conventions
        rules.extend(self._extract_naming_conventions(file_path, content))

        return rules

    def _extract_from_comments(self, content: str, file_path: str) -> list[BusinessRule]:
        """Extract rules from code comments containing keyword markers."""
        rules = []

        # Match single-line comments
        comment_pattern = re.compile(
            r'(?:#|//|--|<!--)\s*(MUST|REQUIRED|CRITICAL|IMPORTANT|WARNING|NOTE|FIXME|TODO|HACK|DEPRECATED|WORKAROUND|ASSUMPTION)[\s:]*(.+)',
            re.IGNORECASE,
        )
        for match in comment_pattern.finditer(content):
            keyword = match.group(1).upper()
            description = match.group(2).strip()
            severity = COMMENT_KEYWORDS.get(keyword, RuleSeverity.INFO)
            rules.append(BusinessRule(
                id=str(uuid.uuid4()),
                rule_type=RuleType.BUSINESS_RULE if keyword in ("MUST", "REQUIRED") else RuleType.ARCHITECTURE_DECISION,
                description=description,
                severity=severity,
                source=file_path,
                confidence=0.7 if keyword in ("MUST", "REQUIRED", "CRITICAL") else 0.5,
            ))

        # Match multi-line docstrings/comments
        docstring_pattern = re.compile(
            r'(?:"""|\'\'\'|<!--)\s*(.+?)\s*(?:"""|\'\'\'|-->)',
            re.DOTALL,
        )
        for match in docstring_pattern.finditer(content):
            doc = match.group(1)
            for keyword, severity in COMMENT_KEYWORDS.items():
                if keyword in doc.upper():
                    # Extract the sentence containing the keyword
                    for sentence in doc.split("."):
                        if keyword.upper() in sentence.upper():
                            rules.append(BusinessRule(
                                id=str(uuid.uuid4()),
                                rule_type=RuleType.BUSINESS_RULE,
                                description=sentence.strip(),
                                severity=severity,
                                source=file_path,
                                confidence=0.6,
                            ))

        return rules

    def _extract_from_patterns(self, content: str, file_path: str) -> list[BusinessRule]:
        """Extract rules by matching known business logic patterns."""
        rules = []
        for pattern, rule_type in BUSINESS_PATTERNS:
            for match in pattern.finditer(content):
                rules.append(BusinessRule(
                    id=str(uuid.uuid4()),
                    rule_type=rule_type,
                    description=match.group(0),
                    severity=RuleSeverity.HIGH,
                    source=file_path,
                    confidence=0.65,
                ))
        return rules

    def _extract_from_decorators(self, content: str, file_path: str) -> list[BusinessRule]:
        """Extract rules from decorators and annotations."""
        rules = []
        for dec_name, rule_type in DECORATOR_PATTERNS.items():
            pattern = re.compile(
                rf'(?:@|@interface\s+){dec_name}\b',
                re.IGNORECASE,
            )
            for match in pattern.finditer(content):
                rules.append(BusinessRule(
                    id=str(uuid.uuid4()),
                    rule_type=rule_type,
                    description=f"Uses @{dec_name} decorator/annotation — indicates {rule_type.value} constraint",
                    severity=RuleSeverity.MEDIUM,
                    source=file_path,
                    confidence=0.55,
                ))
        return rules

    def _extract_validation_rules(self, content: str, file_path: str) -> list[BusinessRule]:
        """Extract data validation rules."""
        rules = []
        # Common validation patterns
        patterns = [
            (re.compile(r'(?:length|len|长度).*?(?:<=|>=|==|<|>)\s*(\d+)', re.IGNORECASE), "length constraint"),
            (re.compile(r'(?:max|min|最大|最小).*?(\d+)', re.IGNORECASE), "range constraint"),
            (re.compile(r'(?:required|必填|必须|mandatory)', re.IGNORECASE), "required field"),
            (re.compile(r'(?:unique|唯一|uniq)', re.IGNORECASE), "unique constraint"),
            (re.compile(r'(?:regex|正则|pattern).*?([\'"](?:\\.|[^\'"])*[\'"])', re.IGNORECASE), "regex validation"),
        ]
        for pattern, desc in patterns:
            for match in pattern.finditer(content):
                rules.append(BusinessRule(
                    id=str(uuid.uuid4()),
                    rule_type=RuleType.DATA_VALIDATION,
                    description=f"{desc}: {match.group(0)}",
                    severity=RuleSeverity.MEDIUM,
                    source=file_path,
                    confidence=0.5,
                ))
        return rules

    def _extract_naming_conventions(self, file_path: Path, content: str) -> list[BusinessRule]:
        """Extract naming convention patterns."""
        rules = []
        # Check file naming conventions
        if file_path.name.startswith("test_"):
            rules.append(BusinessRule(
                id=str(uuid.uuid4()),
                rule_type=RuleType.NAMING_CONVENTION,
                description=f"Test files use 'test_' prefix pattern",
                severity=RuleSeverity.INFO,
                source=str(file_path),
                confidence=0.8,
            ))

        # Check for interface naming (I-prefix in some languages)
        if re.search(r'interface\s+I\w+', content):
            rules.append(BusinessRule(
                id=str(uuid.uuid4()),
                rule_type=RuleType.NAMING_CONVENTION,
                description="Interfaces use 'I' prefix convention",
                severity=RuleSeverity.INFO,
                source=str(file_path),
                confidence=0.75,
            ))

        # Check for private member naming
        if re.search(r'self\._\w+', content) or re.search(r'private\s+\w+\s+_\w+', content):
            rules.append(BusinessRule(
                id=str(uuid.uuid4()),
                rule_type=RuleType.NAMING_CONVENTION,
                description="Private members use underscore prefix",
                severity=RuleSeverity.INFO,
                source=str(file_path),
                confidence=0.7,
            ))

        return rules

    def extract_from_config(self, config_path: Path) -> list[BusinessRule]:
        """Extract business rules from configuration files (YAML, JSON, TOML)."""
        rules = []
        try:
            content = config_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return rules

        # Parse YAML configs
        if config_path.suffix in (".yaml", ".yml"):
            try:
                import yaml
                data = yaml.safe_load(content)
                rules.extend(self._extract_from_dict(data, str(config_path)))
            except Exception:
                pass

        # Parse JSON configs
        elif config_path.suffix == ".json":
            try:
                data = json.loads(content)
                rules.extend(self._extract_from_dict(data, str(config_path)))
            except Exception:
                pass

        return rules

    def _extract_from_dict(self, data: dict, source: str, prefix: str = "") -> list[BusinessRule]:
        """Recursively extract rules from a configuration dictionary."""
        rules = []
        if not isinstance(data, dict):
            return rules

        sensitive_keys = {"password", "secret", "token", "api_key", "private_key"}
        for key, value in data.items():
            full_key = f"{prefix}.{key}" if prefix else key

            if key.lower() in sensitive_keys and isinstance(value, str) and len(value) > 10:
                rules.append(BusinessRule(
                    id=str(uuid.uuid4()),
                    rule_type=RuleType.SECURITY_CONSTRAINT,
                    description=f"Sensitive configuration key '{full_key}' detected — ensure encryption at rest",
                    severity=RuleSeverity.HIGH,
                    source=source,
                    confidence=0.7,
                ))

            if isinstance(value, dict):
                rules.extend(self._extract_from_dict(value, source, full_key))

        return rules

    def check_architecture(
        self, graph, file_path: Path
    ) -> list[ArchitectureConstraint]:
        """Check architecture constraints against the knowledge graph."""
        violations = []

        # Determine the layer of the current file
        file_layer = self._detect_layer(file_path)
        if not file_layer:
            return violations

        # Get all imported modules and check layer constraints
        # (simplified implementation — full version uses the knowledge graph)
        for constraint in self.constraints:
            if constraint.layer_from == file_layer and not constraint.allowed:
                violations.append(constraint)

        return violations

    def _detect_layer(self, file_path: Path) -> Optional[str]:
        """Detect the architecture layer from file path."""
        path_parts = [p.lower() for p in file_path.parts]
        layer_keywords = {
            "controller": ["controller", "handler", "api", "route", "endpoint"],
            "service": ["service", "usecase", "use_case", "business", "domain"],
            "repository": ["repository", "repo", "dao", "data", "persistence"],
            "model": ["model", "entity", "dto", "schema", "domain"],
            "view": ["view", "template", "ui", "component", "page"],
            "infrastructure": ["infrastructure", "infra", "config", "util", "helper"],
        }

        for layer, keywords in layer_keywords.items():
            for part in path_parts:
                if any(kw in part for kw in keywords):
                    return layer
        return None
