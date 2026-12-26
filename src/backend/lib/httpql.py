"""HTTPQL subset V1 — parser et évaluateur.

Syntaxe supportée :
    query     = expr
    expr      = term (('AND' | 'OR') term)*
    term      = 'NOT' term | '(' expr ')' | predicate
    predicate = field op value
    field     = 'verdict' | 'method' | 'path' | 'score' | 'rule.id' | 'tag' | 'bookmarked'
    op        = '=' | '!=' | '>' | '>=' | '<' | '<=' | 'LIKE'
    value     = '"' string '"' | number | 'true' | 'false'

Module autonome, sans dépendance externe.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Union


# ── Exceptions ────────────────────────────────────────────────────────────────

class HttpqlSyntaxError(ValueError):
    """Erreur de syntaxe HTTPQL. Attribut pos : position dans la chaîne."""

    def __init__(self, message: str, pos: int) -> None:
        super().__init__(f"HTTPQL syntax error at position {pos}: {message}")
        self.pos = pos


# ── AST ───────────────────────────────────────────────────────────────────────

@dataclass
class Predicate:
    field: str
    op: str
    value: Any  # str | int | float | bool


@dataclass
class Not:
    expr: "Expr"


@dataclass
class BinOp:
    op: str  # "AND" | "OR"
    left: "Expr"
    right: "Expr"


Expr = Union[Predicate, Not, BinOp]

# ── Tokenizer ─────────────────────────────────────────────────────────────────

_TOKEN_RE = re.compile(
    r"""
    \s*
    (?:
        (AND|OR|NOT)(?!\w)          # mots-clés logiques
        | (true|false)(?!\w)        # booléens
        | (>=|<=|!=|>|<|=|LIKE)     # opérateurs
        | "([^"]*)"                 # chaîne entre guillemets
        | ([-+]?\d+(?:\.\d+)?)      # nombre
        | (rule\.id|verdict|method|path|score|tag|bookmarked)  # champs
        | (\(|\))                   # parenthèses
    )
    \s*
    """,
    re.VERBOSE,
)


def _tokenize(q: str) -> list[tuple[str, Any, int]]:
    """Retourne une liste de (type, valeur, position)."""
    tokens: list[tuple[str, Any, int]] = []
    pos = 0
    while pos < len(q):
        # Sauter les espaces
        m = re.match(r"\s+", q[pos:])
        if m:
            pos += m.end()
            continue
        m = _TOKEN_RE.match(q, pos)
        if m is None or m.start() != pos:
            raise HttpqlSyntaxError(f"caractère inattendu : {q[pos]!r}", pos)
        keyword, boolean, op, string_val, number, field, paren = (
            m.group(1), m.group(2), m.group(3), m.group(4), m.group(5),
            m.group(6), m.group(7),
        )
        if keyword:
            tokens.append(("KW", keyword.upper(), pos))
        elif boolean:
            tokens.append(("BOOL", boolean == "true", pos))
        elif op:
            tokens.append(("OP", op.upper(), pos))
        elif string_val is not None:
            tokens.append(("STR", string_val, pos))
        elif number is not None:
            v: Any = int(number) if "." not in number else float(number)
            tokens.append(("NUM", v, pos))
        elif field:
            tokens.append(("FIELD", field, pos))
        elif paren:
            tokens.append(("PAREN", paren, pos))
        pos = m.end()
    tokens.append(("EOF", None, len(q)))
    return tokens


# ── Parser ────────────────────────────────────────────────────────────────────

class _Parser:
    def __init__(self, tokens: list[tuple[str, Any, int]]) -> None:
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> tuple[str, Any, int]:
        return self._tokens[self._pos]

    def _consume(self) -> tuple[str, Any, int]:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, typ: str, val: Any = None) -> tuple[str, Any, int]:
        tok = self._peek()
        if tok[0] != typ or (val is not None and tok[1] != val):
            expected = f"{typ}({val})" if val is not None else typ
            raise HttpqlSyntaxError(
                f"attendu {expected}, trouvé {tok[0]}({tok[1]!r})", tok[2]
            )
        return self._consume()

    def parse_expr(self) -> Expr:
        left = self._parse_term()
        while self._peek()[0] == "KW" and self._peek()[1] in ("AND", "OR"):
            _, op, _ = self._consume()
            right = self._parse_term()
            left = BinOp(op=op, left=left, right=right)
        return left

    def _parse_term(self) -> Expr:
        tok = self._peek()
        if tok[0] == "KW" and tok[1] == "NOT":
            self._consume()
            inner = self._parse_term()
            return Not(expr=inner)
        if tok[0] == "PAREN" and tok[1] == "(":
            self._consume()
            inner = self.parse_expr()
            self._expect("PAREN", ")")
            return inner
        return self._parse_predicate()

    def _parse_predicate(self) -> Predicate:
        tok = self._peek()
        if tok[0] != "FIELD":
            raise HttpqlSyntaxError(
                f"attendu un champ (verdict, method, path…), trouvé {tok[0]}({tok[1]!r})",
                tok[2],
            )
        _, field, _ = self._consume()
        # opérateur
        tok = self._peek()
        if tok[0] != "OP":
            raise HttpqlSyntaxError(
                f"attendu un opérateur (=, !=, >, LIKE…), trouvé {tok[0]}({tok[1]!r})",
                tok[2],
            )
        _, op, _ = self._consume()
        # valeur
        tok = self._peek()
        if tok[0] == "STR":
            _, value, _ = self._consume()
        elif tok[0] == "NUM":
            _, value, _ = self._consume()
        elif tok[0] == "BOOL":
            _, value, _ = self._consume()
        else:
            raise HttpqlSyntaxError(
                f"attendu une valeur (chaîne entre guillemets, nombre, true/false), "
                f"trouvé {tok[0]}({tok[1]!r})",
                tok[2],
            )
        return Predicate(field=field, op=op, value=value)

    def ensure_eof(self) -> None:
        tok = self._peek()
        if tok[0] != "EOF":
            raise HttpqlSyntaxError(
                f"jeton inattendu après la fin de l'expression : {tok[1]!r}",
                tok[2],
            )


def parse(q: str) -> Expr:
    """Tokenize et parse une chaîne HTTPQL. Lève HttpqlSyntaxError si invalide."""
    if not q or not q.strip():
        raise HttpqlSyntaxError("requête vide", 0)
    tokens = _tokenize(q.strip())
    parser = _Parser(tokens)
    expr = parser.parse_expr()
    parser.ensure_eof()
    return expr


# ── Évaluateur ────────────────────────────────────────────────────────────────

_FIELD_MAP = {
    "verdict":    "verdict",
    "method":     "method",
    "path":       "path",
    "score":      "score",
    "rule.id":    "rule_ids",   # list[str]
    "tag":        "tag",
    "bookmarked": "bookmarked",
}


def _compare(op: str, record_val: Any, query_val: Any) -> bool:
    """Compare record_val et query_val selon l'opérateur."""
    # Comparaisons numériques
    if op in (">", ">=", "<", "<="):
        try:
            rv = float(record_val) if record_val is not None else None
            qv = float(query_val)
        except (TypeError, ValueError):
            return False
        if rv is None:
            return False
        if op == ">":
            return rv > qv
        if op == ">=":
            return rv >= qv
        if op == "<":
            return rv < qv
        if op == "<=":
            return rv <= qv
    if op == "=":
        # bool vs bool, str vs str, None
        if isinstance(query_val, bool):
            return bool(record_val) == query_val
        if record_val is None:
            return query_val is None or query_val == ""
        return str(record_val).lower() == str(query_val).lower()
    if op == "!=":
        return not _compare("=", record_val, query_val)
    if op == "LIKE":
        if record_val is None:
            return False
        s = str(record_val)
        p = str(query_val)
        if p.startswith("%") and p.endswith("%") and len(p) > 1:
            return p[1:-1] in s
        if p.startswith("%"):
            return s.endswith(p[1:])
        if p.endswith("%"):
            return s.startswith(p[:-1])
        return s == p
    return False


def evaluate(expr: Expr, record: dict) -> bool:
    """Évalue l'AST contre un dict de record.

    Champs attendus dans record :
        verdict, method, path, score, rule_ids (list[str]), tag, bookmarked
    """
    if isinstance(expr, BinOp):
        if expr.op == "AND":
            return evaluate(expr.left, record) and evaluate(expr.right, record)
        if expr.op == "OR":
            return evaluate(expr.left, record) or evaluate(expr.right, record)
        raise ValueError(f"BinOp.op inconnu : {expr.op!r}")

    if isinstance(expr, Not):
        return not evaluate(expr.expr, record)

    if isinstance(expr, Predicate):
        record_key = _FIELD_MAP.get(expr.field, expr.field)
        record_val = record.get(record_key)

        # Champ rule.id : correspondance sur n'importe quel élément de la liste
        if expr.field == "rule.id":
            ids: list = record_val if isinstance(record_val, list) else []
            return any(_compare(expr.op, rid, expr.value) for rid in ids)

        return _compare(expr.op, record_val, expr.value)

    raise ValueError(f"Type d'expression inconnu : {type(expr)!r}")
