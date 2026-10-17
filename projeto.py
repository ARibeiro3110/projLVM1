from z3 import *
from math import ceil


def _build_solver(n, capacity, unsafe, T):

    s = Solver()

    N = range(1, n)
    O = [t for t in range(1, T+1) if t % 2 == 1]
    E = [t for t in range(2, T) if t % 2 == 0]

    P = [[Bool(f'p{i},{t}') for t in range(T+1)] for i in range(n)]

    # p(i,t) sse o item i está na margem direita no instante t
    def p(i, t):
        return P[i][t]

    # v(j,t) sse o item j mudou de margem entre os instantes t-1 e t
    def v(j, t):
        if t % 2 == 1:
            return And(Not(p(j,t-1)), p(j,t))
        else:
            return And(p(j,t-1), Not(p(j,t)))

    # (EI) Estado inicial
    for i in range(n):
        s.add(Not(p(i,0)))

    # (EF) Estado final
    for i in N:
        s.add(p(i,T))

    # (I) Agricultor nos instantes ímpares
    for t in O:
        s.add(p(0,t))

    # (M) Movimento da carga
    for i in N:
        for t in O:
            s.add(Implies(p(i,t-1), p(i,t)))
        for t in E:
            s.add(Implies(Not(p(i,t-1)), Not(p(i,t))))

    # (PN) Paragem: condição necessária
    for t in E:
        for i in N:
            s.add(Implies(p(0,t), p(i,t)))

    # (PS) Paragem: condição suficiente
    for t in E:
        s.add(Implies(And([p(i,t-1) for i in N]), p(0,t)))

    # (S) Segurança
    for (a,b) in unsafe:
        for t in O:
            s.add(Or(p(a,t), p(b,t)))
        for t in E:
            s.add(Implies(Not(p(0,t)), Or(Not(p(a,t)), Not(p(b,t)))))

    # (C) Capacidade, omitida quando é trivialmente verdadeira
    if n > 1 and capacity < n:
        for t in range(1,T+1):
            s.add(AtMost(*[v(i,t) for i in N], capacity-1))

    return s, p, N


def _extract_plan(s, p, N, T):

    m = s.model()

    val = lambda i, t: is_true(m[p(i,t)])

    plan = []
    for t in range(1, T+1):
        # Agricultor parado: o plano terminou
        if t % 2 == 0 and val(0,t):
            break
        plan.append([i for i in N if val(i,t) != val(i,t-1)])

    return plan


def river_crossing(n, capacity, unsafe, T):

    if n < 1 or capacity < 1 or T < 1:
        return False

    # Todo o plano tem um número ímpar de travessias
    if T % 2 == 0:
        T -= 1

    s, p, N = _build_solver(n, capacity, unsafe, T)

    if s.check() == sat:
        plan = _extract_plan(s, p, N, T)
        return plan
    else:
        return False


def min_crossings(n, capacity, unsafe, max_T):

    if n < 1 or capacity < 1 or (n > 1 and capacity == 1):
        return False

    # Limite inferior k_min
    low = 1 if n == 1 else 2 * ceil((n - 1) / (capacity - 1)) - 1

    # Todo o plano tem um número ímpar de travessias
    if max_T % 2 == 0:
        max_T -= 1

    if max_T < low:
        return False

    s, p, N = _build_solver(n, capacity, unsafe, max_T)

    # Pesquisa linear crescente, com EF_k passado como hipóteses
    for k in range(low, max_T+1, 2):
        if s.check(*[p(i, k) for i in N]) == sat:
            plan = _extract_plan(s, p, N, k)
            return (len(plan), plan)
    return False


print(river_crossing(4, 2, [(1,2),(2,3)], 7))
print(min_crossings(4, 2, [(1,2),(2,3)], 7))
