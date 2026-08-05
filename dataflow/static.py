from __future__ import annotations

import ast
import builtins
import dataclasses
import rustworkx


@dataclasses.dataclass
class DataflowStmt:
    stmt: ast.stmt
    uses: frozenset[str]
    modifies: frozenset[str]


class DependencyAnalyzer(ast.NodeVisitor):
    def __init__(self, defs: frozenset[str]) -> None:
        self.uses = [set[str]()]
        self.modifies = [set[str]()]
        self.pre_defs = set(defs)
        self.defs = [set[str]()]
        self.lhs = [False]

    def visit_Name(self, node: ast.Name) -> None:
        if not self.lhs[-1]:
            for i, (uses, def_) in enumerate(list(zip(self.uses, self.defs))[::-1]):
                if node.id in def_:
                    uses.add(node.id)
                    break
            else:
                if node.id in self.pre_defs:
                    self.uses[0].add(node.id)
                else:
                    raise ValueError(f"{node.id!r} is undefined")
        else:
            if node.id in self.defs[-1]:
                self.modifies[-1].add(node.id)
            else:
                self.defs[-1].add(node.id)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.defs[-1].add(node.name)
        new_defs = {
            arg.arg
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs 
        }
        for decorator in node.decorator_list:
            self.visit(decorator)
        if node.returns:
            self.visit(node.returns)
        for type_param in node.type_params:
            self.visit(type_param)
        self.defs.append(new_defs)
        self.uses.append(set())
        self.modifies.append(set())
        for stmt in node.body:
            self.visit(stmt)
        self.defs.pop()
        self.uses.pop()
        self.modifies.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.visit_FunctionDef(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.defs[-1].add(node.name)
        for base in node.bases:
            self.visit(base)
        for keyword in node.keywords:
            # ignore keyword.arg
            self.visit(keyword.value)
        for decorator in node.decorator_list:
            self.visit(decorator)
        for type_param in node.type_params:
            self.visit(type_param)
        self.defs.append(set())
        self.uses.append(set())
        self.modifies.append(set())
        for stmt in node.body:
            self.visit(stmt)
        self.defs.pop()
        self.uses.pop()
        self.modifies.pop()

    def visit_Subscript(self, node: ast.Subscript) -> None:
        # Slice is always treated as RHS expression
        self.enter_rhs(node.slice)
        if self.lhs[-1]:
            # a[...] = ...
            # a is mutated (read and written to)
            self.enter_lhs(node.value)
            self.enter_rhs(node.value)
        else:
            self.visit(node.value)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if self.lhs[-1]:
            # a.b = ...
            # a is mutated (read and written to)
            self.enter_lhs(node.value)
            self.enter_rhs(node.value)
        else:
            self.visit(node.value)

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            self.enter_lhs(target)
        self.enter_rhs(node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self.enter_lhs(node.target)
        self.visit(node.annotation)
        if node.value:
            self.visit(node.value)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        # target acts as rhs and lhs
        self.enter_lhs(node.target)
        self.visit(node.target)
        self.visit(node.value)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.enter_lhs(node.target)
        self.visit(node.value)

    def visit_For(self, node: ast.For) -> None:
        self.enter_lhs(node.target)
        self.visit(node.iter)
        for stmt in node.body:
            self.visit(stmt)
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.enter_lhs(node.target)
        self.visit(node.iter)
        for stmt in node.body:
            self.visit(stmt)
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_With(self, node: ast.With) -> None:
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars:
                self.enter_lhs(item.optional_vars)

    def enter_lhs(self, node: ast.AST) -> None:
        lhs_copy = list(self.lhs)
        self.lhs.append(True)
        self.visit(node)
        self.lhs.pop()
        assert self.lhs == lhs_copy

    def enter_rhs(self, node: ast.AST) -> None:
        lhs_copy = list(self.lhs)
        self.lhs.append(False)
        self.visit(node)
        self.lhs.pop()
        assert self.lhs == lhs_copy        

    def enter_scope_and_define(self, name: str) -> None:
        self.defs[-1].add(name)
        self.uses.append(set())
        self.modifies.append(set())
        self.defs.append(set())

def analyze_stmt(
        stmt: ast.stmt,
        defs: frozenset[str],
) -> DataflowStmt:
    analyzer = DependencyAnalyzer(defs)
    analyzer.visit(stmt)

    return DataflowStmt(
        stmt,
        frozenset(analyzer.uses[0]),
        frozenset(analyzer.modifies[0] | analyzer.defs[0]),
    )


def analyze_stmts(
        stmts: list[ast.stmt],
) -> rustworkx.PyDAG[ast.stmt | str, str]:
    definer = {}
    defs = frozenset(dir(builtins))
    dag = rustworkx.PyDAG[ast.stmt | str, str](
        check_cycle=True,
        multigraph=True,
    )
    builtins_node = dag.add_node("__builtin__")
    for def_ in defs:
        definer[def_] = builtins_node
    for stmt in stmts:
        df_stmt = analyze_stmt(stmt, defs)
        defs = defs | df_stmt.modifies
        stmt_node = dag.add_node(stmt)
        for use in df_stmt.uses:
            dag.add_edge(definer[use], stmt_node, use)
        for modified in df_stmt.modifies:
            definer[modified] = stmt_node
    return dag


if __name__ == "__main__":
    import pathlib
    source = """
a = e = d = 1
def c():
    b = a
b = open(a) + c()
for d in e:
    b += a + c()
print(d)
"""
    module = ast.parse(source)
    assert isinstance(module, ast.Module)
    stmts = module.body
    dot_source = analyze_stmts(stmts).to_dot(
        node_attr=lambda node: {"label": node} if isinstance(node, str) else {"label": ast.unparse(node)},
        edge_attr=lambda edge: {"label": edge},
    )
    pathlib.Path("test.dot").write_text(dot_source)
