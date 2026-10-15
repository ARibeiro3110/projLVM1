from z3 import *
from math import ceil


def _build_solver(n, capacity, unsafe, T):

    s = Solver()

    N = range(1, n)
    O = [i for i in range(1, T+1) if i % 2 == 1]
    E = [i for i in range(2, T) if i % 2 == 0]

    P = [[Bool(f'p{i},{t}') for t in range(T+1)] for i in range(n)]

    def p(j, t):
        return P[j][t]

    # v(j,t) sse o item j mudou de margem na travessia t
    def v(j, t):
        if t % 2 == 1:
            return And(Not(p(j,t-1)), p(j,t))
        else:
            return And(p(j,t-1), Not(p(j,t)))

    # Estado inicial
    for i in range(n):
        s.add(Not(p(i,0)))

    # Objetivo
    for i in N:
        s.add(p(i,T))

    # Agricultor nos instantes ímpares
    for t in O:
        s.add(p(0,t))
    # TODO: trocar para p(0,0) false e p(0,t) true para t ímpar?

    # Movimentos não permitidos
    for i in N:
        for t in O:
            s.add(Implies(p(i,t-1), p(i,t)))
        for t in E:
            s.add(Implies(Not(p(i,t-1)), Not(p(i,t))))

    # Paragem só com todos na direita
    for t in E:
        for i in N:
            s.add(Implies(p(0,t), p(i,t)))

    # Paragem quando toda a carga está na direita
    for t in E:
        s.add(Implies(And([p(i,t-1) for i in N]), p(0,t)))

    # Segurança
    for (a,b) in unsafe:
        for t in O:
            s.add(Or(p(a,t), p(b,t)))
        for t in E:
            s.add(Implies(Not(p(0,t)), Or(Not(p(a,t)), Not(p(b,t)))))

    # Capacidade
    if n > 1 and capacity < n:
        for t in range(1,T+1):
            s.add(AtMost(*[v(i,t) for i in N], capacity-1))

    return s, p, N


def _extract_plan(s, p, N, T):
    
    m = s.model()

    val = lambda i, t: is_true(m[p(i,t)])

    plan = []
    for t in range(1, T+1):
        if t % 2 == 0 and val(0,t):
            break
        plan.append([i for i in N if val(i,t) != val(i,t-1)])

    return plan


def river_crossing(n, capacity, unsafe, T):

    if n < 1 or capacity < 1 or T < 1:
        return False

    # Se T é par e existe um plano, então existe um plano com T-1 travessias
    if T % 2 == 0:
        T -= 1

    s, p, N = _build_solver(n, capacity, unsafe, T)

    if s.check() == sat:
        plan = _extract_plan(s, p, N, T)
        # print("Plan for T =", T, ":", plan)
        return plan
    else:
        # print("No plan found for T =", T)
        return False


def min_crossings(n, capacity, unsafe, max_T):

    c = capacity - 1

    if n < 1 or max_T < 1:
        return False

    if n == 1:
        low = 1
    elif c <= 0:
        return False
    else:
        low = max(1, 2 * ceil((n - 1) / c) - 1)

    if max_T % 2 == 0:
        max_T -= 1

    if max_T < low:
        return False

    plan = river_crossing(n, capacity, unsafe, max_T)

    if not plan:
        return False

    high = len(plan)

    while low < high:
        mid = (low + high) // 2
        plan_mid = river_crossing(n, capacity, unsafe, mid)
        if plan_mid:
            plan = plan_mid
            high = len(plan)
        else:
            low = mid + 2

    return (high, plan)


river_crossing(4, 2, [(1,2),(2,3)], 7)
min_crossings(4, 2, [(1,2),(2,3)], 7)
