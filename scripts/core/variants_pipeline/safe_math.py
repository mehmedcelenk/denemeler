"""Interpret a bounded AST; never execute supplied Python code."""
import ast
import operator
import signal
from fractions import Fraction
from .safe_funcs import call, checked

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
       ast.BitOr: operator.or_, ast.BitAnd: operator.and_, ast.BitXor: operator.xor}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
           ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
           ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}
FUNCTIONS = {'set', 'frozenset', 'len', 'sorted', 'range', 'min', 'max', 'sum',
             'comb', 'factorial', 'gcd', 'lcm'}


def calculate(expression, params):
    if not isinstance(expression, str) or len(expression) > 500:
        raise ValueError('Geçersiz ifade')
    tree = ast.parse(expression, mode='eval')
    if len(list(ast.walk(tree))) > 120:
        raise ValueError('İfade çok karmaşık')
    env = {}
    for key, value in params.items():
        if type(value) is int:
            env[key] = checked(value)
        elif isinstance(value, (list, set, frozenset)):
            env[key] = checked(value.copy())
        else:
            raise ValueError('Parametre türü geçersiz')
    budget = [10000]

    def visit(node, scope):
        budget[0] -= 1
        if budget[0] < 0:
            raise ValueError('İşlem sınırı')
        if isinstance(node, ast.Expression):
            return visit(node.body, scope)
        if isinstance(node, ast.Constant) and type(node.value) in (int, bool):
            return checked(node.value)
        if isinstance(node, ast.Name) and node.id in scope:
            return scope[node.id]
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = [visit(x, scope) for x in node.elts]
            return checked({ast.List: list, ast.Tuple: tuple, ast.Set: set}[type(node)](values))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Not)):
            value = visit(node.operand, scope)
            return checked(not value if isinstance(node.op, ast.Not) else +value if isinstance(node.op, ast.UAdd) else -value)
        if isinstance(node, ast.BinOp) and (type(node.op) in OPS or isinstance(node.op, ast.Div)):
            left, right = visit(node.left, scope), visit(node.right, scope)
            if isinstance(node.op, ast.Pow) and (type(right) is not int or abs(right) > 8):
                raise ValueError('Üs sınırı')
            if isinstance(node.op, ast.Mult) and (not isinstance(left, (int, Fraction)) or not isinstance(right, (int, Fraction))):
                raise ValueError('Çarpım türü')
            result = Fraction(left, right) if isinstance(node.op, ast.Div) else OPS[type(node.op)](left, right)
            return checked(result)
        if isinstance(node, ast.Compare):
            left = visit(node.left, scope)
            for op, other in zip(node.ops, node.comparators):
                if type(op) not in COMPARE:
                    raise ValueError('Karşılaştırma yasak')
                right = visit(other, scope)
                if not COMPARE[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return visit(node.body if visit(node.test, scope) else node.orelse, scope)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS and not node.keywords:
            return call(node.func.id, [visit(arg, scope) for arg in node.args])
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            if len(node.generators) > 2:
                raise ValueError('Kapsama derinliği')
            values = []
            def generate(index, local):
                if index == len(node.generators):
                    values.append(visit(node.elt, local))
                    checked(values)
                    return
                gen = node.generators[index]
                if gen.is_async or not isinstance(gen.target, ast.Name) or gen.target.id in FUNCTIONS:
                    raise ValueError('Kapsama hedefi')
                iterable = visit(gen.iter, local)
                if not isinstance(iterable, (list, tuple, set, frozenset, range)):
                    raise ValueError('Kapsama kaynağı')
                for item in iterable:
                    inner = {**local, gen.target.id: item}
                    if all(visit(condition, inner) for condition in gen.ifs):
                        generate(index + 1, inner)
            generate(0, scope)
            return checked(set(values) if isinstance(node, ast.SetComp) else values)
        raise ValueError('İzin verilmeyen ifade')

    def timeout(_signum, _frame):
        raise TimeoutError('İfade zaman aşımı')

    previous = signal.signal(signal.SIGALRM, timeout)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, 1)
    try:
        result = visit(tree, env)
        if not isinstance(result, (int, Fraction, set, frozenset)):
            raise ValueError('Sonuç türü desteklenmiyor')
        return result
    finally:
        signal.setitimer(signal.ITIMER_REAL, *previous_timer)
        signal.signal(signal.SIGALRM, previous)
