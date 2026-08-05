import ast
import rustworkx
import dataflow.lib


def analyze_stmt_string(stmt_str: str) -> dataflow.lib.DataflowStmt:
    stmt = ast.parse(stmt_str).body[0]
    assert isinstance(stmt, ast.stmt)
    return dataflow.lib.analyze_stmt(stmt, frozenset({"a", "b", "c", "d", "e"}))


def test_func() -> None:
    stmt = analyze_stmt_string("def d():\n  a = b\n  c = a")
    assert stmt.uses == frozenset({"b"})
    assert stmt.modifies == frozenset({"d"})


def test_for() -> None:
    stmt = analyze_stmt_string("for a in b:\n  c = d\n  e = c")
    # use of "c" is a bit over-conservative
    # the analysis is not "flow-sensitive",
    # it is as though we don't know what order the lines go.
    # TODO
    assert stmt.uses == frozenset({"b", "d", "c"})
    assert stmt.modifies == frozenset({"a", "c", "e"})


def test_attr() -> None:
    stmt = analyze_stmt_string("a.b = c.d")
    assert stmt.uses == frozenset({"a", "c"})
    assert stmt.modifies == frozenset({"a"})


def test_equals_chain() -> None:
    stmt = analyze_stmt_string("a = b = c")
    assert stmt.uses == frozenset({"c"})
    assert stmt.modifies == frozenset({"a", "b"})


def test_subscript() -> None:
    stmt = analyze_stmt_string("a[b] = c[d]")
    assert stmt.uses == frozenset({"a", "b", "c", "d"})
    assert stmt.modifies == frozenset({"a"})


def test_imports() -> None:
    stmt = analyze_stmt_string("from a import b")
    assert stmt.uses == frozenset({})
    assert stmt.modifies == frozenset({"b"})
