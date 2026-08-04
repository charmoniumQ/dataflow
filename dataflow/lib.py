from __future__ import annotations

import ast
import collections
import dataclasses
import pathlib


class DataflowGraph:
    pass


class DataflowNode:
    pass


@dataclasses.dataclass
class Assignment(DataflowNode):
    node: ast.stmt
    outputs: collections.abc.Seq[Identifier]
    inputs: collections.abc.Seq[Identifier]


@dataclasses.dataclass
class Code(DataflowNode):
    node: ast.stmt
    outputs: collections.abc.Seq[Identifier]
    inputs: collections.abc.Seq[Identifier]


class Identifier(str):
    pass


def get_defs_uses_from_stmts(
        node: ast.stmt,
        defs: set[Identifier],
        uses: set[Identifier],
) -> None:
    match node:
        case ast.Assign():
            for elt in node.targets:
                get_defs_uses_from_lhs(elt, defs, uses)
        case ast.AnnAssign():
            get_defs_uses_from_lhs(node.target, defs, uses)
        case ast.AugAssign():
            get_defs_uses_from_lhs(node.target, defs, uses)


def get_defs_uses_from_lhs(
        node: ast.Expr,
        defs: set[Identifier],
        uses: set[Identifier],
) -> set[Identifier]:
    match node:
        case ast.Name():
            uses.add(Identifier(node.id))
        case ast.Tuple() | ast.List():
            for elt in node.elts:
                get_defs_uses_from_lhs(elt, defs, uses)
        case ast.Attribute():
            get_defs_uses_from_lhs(node.value, defs, uses)
            get_defs_uses_from_rhs(node.value, defs, uses)
        case ast.Subscript():
            get_defs_uses_from_lhs(node.value, defs, uses)
            get_defs_uses_from_rhs(node.slice, defs, uses)
        case _:
            raise TypeError(f"Unexpected {type(node).__name__}: {node}")


def get_defs_uses_from_rhs(
        node: ast.Expr,
        defs: set[Identifier],
        uses: set[Identifier],
) -> set[Identifier]:
    match node:
        case ast.BoolOp():
            for value in node.valus:
                get_uses_from_rhs(value, defs, uses)
        case NamedExpr():
            get_defs_uses_from_lhs(node.target)
            get_defs_uses_from_rhs(node.value)
        case ast.BinOp():
            get_uses_from_rhs(value.left, defs, uses)
            get_uses_from_rhs(value.right, defs, uses)
        case ast.UnaryOp():
            get_uses_from_rhs(value.operand, defs, uses)
        case ast.Lambda():
            raise NotImplementedError()
        case ast.IfExp():
            get_uses_from_rhs(value.test, defs, uses)
            get_uses_from_rhs(value.body, defs, uses)
            get_uses_from_rhs(value.orelse, defs, uses)


@dataclasses.dataclass
class DataflowHelper(ast.NodeVisitor):
    used: set[Identifier]
    defines: set[Identifier]

    def visit_AnnAssign(node: ast.AnnAssign) -> None:
        self.visit(node.value)
        self.visit(node.annotation)
        self.defines.update(get_assign_target(node.target))


def main(
        source: str,
        filename: str = "<unknown>",
) -> DataflowGraph:
    module = ast.parse(
        source,
        filename=filename,
        type_comments=True,
    )
    for statement in module.body:
