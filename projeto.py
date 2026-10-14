from z3 import *
from itertools import combinations


def river_crossing(n, capacity, unsafe, T):

    s = Solver()

    if n < 1 or capacity < 1 or T < 1:
        return False

    # Se T é par e existe um plano, então existe um plano com T-1 travessias
    if T % 2 == 0:
        T = T - 1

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
    s.add(And([Not(p(i,0)) for i in range(n)]))

    # Objetivo
    s.add(And([p(i,T) for i in N]))

    # Agricultor nos instantes ímpares
    s.add(And([p(0,t) for t in O]))
    # TODO: trocar para p(0,0) false e p(0,t) true para t ímpar?

    # Movimentos não permitidos
    s.add(And([And([Implies(p(i,t-1), p(i,t)) for i in N]) for t in O]))
    s.add(And([And([Implies(Not(p(i,t-1)), Not(p(i,t))) for i in N]) for t in E]))

    # Paragem só com todos na direita
    s.add(And([Implies(p(0,t), And([p(i,t) for i in N])) for t in E]))

    # Paragem quando toda a carga está na direita
    s.add(And([Implies(And([p(i,t-1) for i in N]), p(0,t)) for t in E]))

    # Segurança
    s.add(And([And([And(Implies(p(0,t), Or(p(a,t), p(b,t))), Implies(Not(p(0,t)), Or(Not(p(a,t)), Not(p(b,t))))) for t in range(1,T+1)]) for (a,b) in unsafe]))
    # TODO: alternativa por paridade?

    # Capacidade
    subsets = list(combinations(N, capacity))
    s.add(And([And([And(Not(And([v(i,t) for i in S]))) for S in subsets]) for t in range(1,T+1)]))
    # TODO: implementar contador sequencial?

    if s.check() == sat:
        m = s.model()

        def val(i, t):
            return is_true(m[p(i,t)])

        plan = []
        for t in range(1, T+1):
            if t % 2 == 0 and val(0,t):
                break
            plan.append([i for i in N if val(i,t) != val(i,t-1)])
        print("Plan for T =", T, ":", plan)
        return plan
    else:
        print("No plan found for T =", T)
        return False


def min_crossings(n, capacity, unsafe, max_T):

    plan = river_crossing(n, capacity, unsafe, max_T)

    if not plan:
        return False

    low = 1
    # TODO: melhorar low
    high = len(plan)

    while low < high:
        mid = int((low + high)/2)
        plan_mid = river_crossing(n, capacity, unsafe, mid)
        if plan_mid:
            plan = plan_mid
            high = len(plan)
        else:
            low = mid + 2

    return (high, plan)


river_crossing(4, 2, [(1,2),(2,3)], 7)
min_crossings(4, 2, [(1,2),(2,3)], 7)
