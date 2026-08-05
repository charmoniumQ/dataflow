a = 1
def foo(x):
    return bar(x+1) + x
def bar(y):
    return y*2
b = bar(foo(foo(a)))
c = a + b + b
d = a + b + len(foo.__name__)
print(d)
