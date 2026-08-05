from __future__ import annotations
import ast
import dis
import pathlib
import sys



def run_file(file: pathlib.Path) -> None:
    module = ast.parse(
        file.read_text(),
        filename=str(file),
    )
    
    reads = set()
    writes = set()

    def tracer(frame, event, arg):
        frame.f_trace_opcodes = True
        if event == "call" and frame.f_code.co_filename == "<string>":
            frame.f_trace_opcodes = True
        elif event == "opcode":
            instruction = next(
                i for i in dis.get_instructions(frame.f_code)
                if i.offset == frame.f_lasti
            )

            if instruction.opname in {"LOAD_GLOBAL", "LOAD_NAME"}:
                reads.add(instruction.argval)
            elif instruction.opname in {"STORE_GLOBAL", "STORE_NAME"}:
                writes.add(instruction.argval)
        return tracer

    globals_ = {"__name__": "__main__", "__builtins__": __builtins__}
    for stmt in module.body:
        stmt_str = ast.unparse(stmt)
        sys.settrace(tracer)
        exec(stmt_str, globals=globals_)
        sys.settrace(None)
        print(repr(ast.unparse(stmt)), reads, writes)
        for var, val in globals_.items():
            print("  ", var, type(val))
        reads.clear()
        writes.clear()


if __name__ == "__main__":
    run_file(pathlib.Path(sys.argv[1]))
