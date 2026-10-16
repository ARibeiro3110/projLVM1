# RIVER_MODULE=projeto RUN_LARGE=1 RUN_EXTREME=0 RUN_STRESS=0 pytest -v --durations=20 test_river_crossing.py
"""
Testes para o Projeto 1 de LVM — travessia do rio (river_crossing e min_crossings).

COMO USAR
---------
1. Coloque as funções `river_crossing` e `min_crossings` num ficheiro .py
   (por exemplo, exporte o notebook para `projeto.py`), na mesma pasta que
   este ficheiro de testes.
2. Corra:
       RIVER_MODULE=projeto pytest -v test_river_crossing.py
   (no Windows/PowerShell: $env:RIVER_MODULE="projeto"; pytest -v test_river_crossing.py)

   Se o módulo se chamar `projeto`, a variável RIVER_MODULE é dispensável.

3. Escalões de testes:
   - pequenos e médios (n <= 16): correm sempre; segundos no total.
   - grandes (n até ~60):         correm por omissão; desativar com RUN_LARGE=0.
                                   Com uma codificação como a do relatório, cada
                                   teste demora segundos (até ~1 min).
   - extremos (n até 501, |unsafe| até 44 850): só com RUN_EXTREME=1.
                                   Cada teste pode demorar vários minutos, sobretudo
                                   a construir a fórmula.
   - stress (RUN_STRESS=1): instâncias em que provar a otimalidade é muito difícil
                                   para SAT (muita simetria, ou um problema de
                                   cobertura de vértices escondido). Com a
                                   codificação do relatório e um limite de 90 s
                                   por chamada, o solucionador de referência NÃO
                                   as resolveu. Servem para medir os limites da
                                   implementação, não para passar sempre.
                                   Os casos "empty" tornam-se triviais se o código
                                   usar o limite inferior k_min (devolver False logo
                                   quando T < k_min; parar a minimização quando o
                                   plano encontrado tem comprimento k_min).
   Dica: `pytest -v -x --durations=20` mostra os testes mais lentos; com o
   pacote pytest-timeout pode usar `--timeout=300`.

COMO SÃO VERIFICADOS OS RESULTADOS
----------------------------------
O código a testar NUNCA é usado para obter valores esperados. Cada plano
devolvido é verificado por simulação (`check_plan`, abaixo): formato, carga
do lado do agricultor, capacidade, segurança após cada travessia e estado
final. Os comprimentos mínimos esperados vêm de quatro fontes independentes:

  (a) pesquisa em largura exaustiva no espaço de estados (`bfs_min`, neste
      ficheiro), executada durante os testes para instâncias pequenas;
  (b) tabelas pré-calculadas com pesquisa em largura exaustiva (instâncias médias);
  (c) resultados demonstrados (fórmulas fechadas e teoremas; ver abaixo);
  (d) para alguns grafos aleatórios grandes, um solucionador de referência
      independente (codificação própria, validada contra pesquisa exaustiva),
      claramente assinalado.

RESULTADOS TEÓRICOS USADOS (c = capacity - 1, G = grafo dos pares inseguros
sobre a carga, tau(G) = cardinal mínimo de uma cobertura de vértices de G):

  T1. Todo o plano tem comprimento ímpar k >= max(1, 2*ceil((n-1)/c) - 1);
      se c = 0 e n > 1, não há plano. Sem pares inseguros o limite é atingido
      (leva-se c itens de cada vez e regressa-se sozinho).
  T2. Se c < tau(G), não há plano: após a 1.ª travessia, a margem esquerda
      fica sem agricultor, logo os itens que lá ficam formam um conjunto
      independente; os transportados formam portanto uma cobertura de vértices.
  T3. Se c >= n-1, o mínimo é 1 (leva-se tudo de uma vez), sejam quais forem
      os pares inseguros.
  T4. Se G é bipartido com partes A, B (todas as n-1 cargas repartidas),
      max(|A|,|B|) <= c < n-1, o mínimo é 3: leva-se A, regressa-se sozinho
      (A e B são independentes), leva-se B; e T1 dá k >= 3.
  T5. Grafo completo K_m (m = n-1 cargas) com c = m-1: mínimo 3 (leva-se
      m-1 itens, traz-se m-2 de volta, leva-se m-1); com c <= m-2, T2 dá
      impossibilidade.
  T6. Se c >= tau(G) + r, com r >= 1, existe plano com no máximo
      2*ceil((n-1-tau)/r) - 1 travessias: com uma cobertura mínima S, cada
      ida leva S e r itens do conjunto independente restante, cada regresso
      traz S de volta.

FONTES DAS INSTÂNCIAS
---------------------
  - Lobo, cabra e couve: Alcuin de York, "Propositiones ad acuendos iuvenes"
    (séc. VIII); enunciado do projeto. https://en.wikipedia.org/wiki/River_crossing_puzzle
  - Número de Alcuin de um grafo (capacidade mínima do barco para um grafo
    de conflitos): Csorba, Hurkens, Woeginger, "The Alcuin number of a graph
    and its connections to the vertex cover number", SIAM J. Discrete Math.
    (https://epubs.siam.org/doi/10.1137/080736661), que mostra que esse número
    é tau(G) ou tau(G)+1; e "Some New Results in the Alcuin Number of Graphs"
    (https://arxiv.org/abs/1409.6949), que mostra, p. ex., que as estrelas
    K_{1,m} com m >= 3 precisam de c = 2 (classe dois), enquanto caminhos,
    ciclos e outros grafos sem garras precisam apenas de c = tau(G).
    Nessa literatura a capacidade conta apenas a carga, isto é, corresponde a c.
"""

import importlib
import itertools
import math
import operator
import os
import random
from collections import deque

import pytest

# --------------------------------------------------------------------------
# Importação do código a testar
# --------------------------------------------------------------------------

MODULE_NAME = os.environ.get("RIVER_MODULE", "projeto")
RUN_LARGE = os.environ.get("RUN_LARGE", "1") != "0"
RUN_EXTREME = os.environ.get("RUN_EXTREME", "0") == "1"
RUN_STRESS = os.environ.get("RUN_STRESS", "0") == "1"

large = pytest.mark.skipif(not RUN_LARGE, reason="instâncias grandes desativadas (RUN_LARGE=0)")
extreme = pytest.mark.skipif(not RUN_EXTREME, reason="instâncias extremas: ativar com RUN_EXTREME=1")
stress = pytest.mark.skipif(not RUN_STRESS, reason="instâncias de stress: ativar com RUN_STRESS=1")


@pytest.fixture(scope="session")
def sol():
    return importlib.import_module(MODULE_NAME)


class _TempoPorTeste:
    """Plugin que acrescenta o tempo de cada teste ao resultado: "PASSED [0.09s]"."""

    @pytest.hookimpl(tryfirst=True)
    def pytest_report_teststatus(self, report, config):
        if report.when != "call" or hasattr(report, "wasxfail"):
            return None
        tempo = f"[{report.duration:.2f}s]"
        if report.passed:
            return "passed", ".", (f"PASSED {tempo}", {"green": True})
        if report.failed:
            return "failed", "F", (f"FAILED {tempo}", {"red": True})
        return None


@pytest.fixture(scope="session", autouse=True)
def _tempo_por_teste(request):
    plugin = _TempoPorTeste()
    request.config.pluginmanager.register(plugin, "tempo_por_teste")
    yield
    request.config.pluginmanager.unregister(plugin)


# --------------------------------------------------------------------------
# Geradores de grafos de pares inseguros (sobre a carga 1..m)
# --------------------------------------------------------------------------

def path_graph(m):
    return [(i, i + 1) for i in range(1, m)]


def cycle_graph(m):
    return path_graph(m) + ([(m, 1)] if m >= 3 else [])


def star_graph(m):
    """Centro 1, folhas 2..m."""
    return [(1, j) for j in range(2, m + 1)]


def complete_graph(m):
    return [(a, b) for a in range(1, m + 1) for b in range(a + 1, m + 1)]


def matching_graph(M):
    """M pares disjuntos (1,2), (3,4), ..., (2M-1, 2M)."""
    return [(2 * i - 1, 2 * i) for i in range(1, M + 1)]


def triangles_graph(t):
    """t triângulos disjuntos sobre 3t itens."""
    U = []
    for i in range(t):
        a, b, c = 3 * i + 1, 3 * i + 2, 3 * i + 3
        U += [(a, b), (b, c), (a, c)]
    return U


def random_graph(m, p, seed):
    rng = random.Random(seed)
    return [(a, b) for a in range(1, m + 1) for b in range(a + 1, m + 1) if rng.random() < p]


GRAPHS = {
    "path": path_graph,
    "cycle": cycle_graph,
    "star": star_graph,
    "complete": complete_graph,
    "matching": matching_graph,
    "triangles": triangles_graph,
    "empty": lambda m: [],
}


# --------------------------------------------------------------------------
# Verificador independente de planos
# --------------------------------------------------------------------------

def check_plan(n, capacity, unsafe, plan, max_len=None):
    """Simula o plano e falha (AssertionError) se não for válido."""
    assert isinstance(plan, (list, tuple)), f"o plano deve ser uma lista, obtido {type(plan).__name__}: {plan!r}"
    if max_len is not None:
        assert len(plan) <= max_len, f"plano com {len(plan)} travessias, mas o limite é {max_len}"
    pos = [0] * n  # 0 = margem esquerda, 1 = margem direita; pos[0] = agricultor
    for t, crossing in enumerate(plan, start=1):
        try:
            items = [operator.index(x) for x in crossing]
        except TypeError:
            raise AssertionError(f"travessia {t}: {crossing!r} não é uma coleção de inteiros")
        assert len(set(items)) == len(items), f"travessia {t}: itens repetidos {items}"
        assert len(items) <= capacity - 1, (
            f"travessia {t}: {len(items)} itens de carga, mas a capacidade é {capacity} "
            f"(agricultor incluído)")
        for i in items:
            assert 1 <= i <= n - 1, f"travessia {t}: item {i} fora de 1..{n - 1} (o agricultor, 0, não se lista)"
            assert pos[i] == pos[0], f"travessia {t}: item {i} não está na margem do agricultor"
        pos[0] ^= 1
        for i in items:
            pos[i] ^= 1
        for a, b in unsafe:
            assert not (pos[a] == pos[b] != pos[0]), (
                f"após a travessia {t}: par inseguro ({a},{b}) sozinho na margem "
                f"{'direita' if pos[a] else 'esquerda'}")
    assert all(pos), f"no fim do plano nem todos estão na margem direita: {pos}"
    return len(plan)


def assert_false(result, what):
    assert result is False, f"{what}: esperado False, obtido {result!r}"


def unpack_min(result, what):
    assert isinstance(result, (tuple, list)) and len(result) == 2, (
        f"{what}: esperado um par (k, plano), obtido {result!r}")
    return result[0], result[1]


# --------------------------------------------------------------------------
# Referência exaustiva (BFS sobre os 2^n estados) — só para n pequeno
# --------------------------------------------------------------------------

def bfs_min(n, capacity, unsafe):
    """Número mínimo de travessias (ou None se impossível), por pesquisa exaustiva."""
    c = capacity - 1
    full = (1 << n) - 1

    def safe(s):
        f = s & 1
        for a, b in unsafe:
            x, y = (s >> a) & 1, (s >> b) & 1
            if x == y and x != f:
                return False
        return True

    dist = {0: 0}
    q = deque([0])
    while q:
        s = q.popleft()
        if s == full:
            return dist[s]
        side = s & 1
        here = [i for i in range(1, n) if ((s >> i) & 1) == side]
        for k in range(0, min(c, len(here)) + 1):
            for S in itertools.combinations(here, k):
                ns = s ^ 1
                for i in S:
                    ns ^= 1 << i
                if ns not in dist and safe(ns):
                    dist[ns] = dist[s] + 1
                    q.append(ns)
    return None


def k_lower_bound(n, capacity):
    c = capacity - 1
    if n == 1:
        return 1
    if c == 0:
        return None
    return max(1, 2 * math.ceil((n - 1) / c) - 1)


# --------------------------------------------------------------------------
# Rotinas de teste comuns
# --------------------------------------------------------------------------

def run_feasible(sol, n, capacity, unsafe, k, slack=6, check_even=True, check_below=True):
    """k = número mínimo de travessias conhecido."""
    # river_crossing com T = k: tem de haver plano
    plan = sol.river_crossing(n, capacity, unsafe, k)
    assert plan is not False, f"river_crossing(T={k}) devolveu False, mas existe plano com {k} travessias"
    check_plan(n, capacity, unsafe, plan, max_len=k)
    assert len(plan) == k, f"com T = mínimo = {k}, o plano tem de ter exatamente {k} travessias"
    # T = k - 1 (par): não há plano
    if check_below and k >= 2:
        assert_false(sol.river_crossing(n, capacity, unsafe, k - 1), f"river_crossing(T={k - 1})")
    # T = k + 1 (par): há plano, no máximo k + 1 travessias (logo exatamente k)
    if check_even:
        plan = sol.river_crossing(n, capacity, unsafe, k + 1)
        assert plan is not False, f"river_crossing(T={k + 1}) devolveu False"
        check_plan(n, capacity, unsafe, plan, max_len=k + 1)
    # min_crossings com folga
    kk, plan = unpack_min(sol.min_crossings(n, capacity, unsafe, k + slack), f"min_crossings(max_T={k + slack})")
    assert kk == k, f"min_crossings devolveu k={kk}, o mínimo é {k}"
    check_plan(n, capacity, unsafe, plan)
    assert len(plan) == kk, f"min_crossings devolveu k={kk} mas um plano com {len(plan)} travessias"
    # min_crossings com max_T insuficiente
    if check_below and k >= 2:
        assert_false(sol.min_crossings(n, capacity, unsafe, k - 1), f"min_crossings(max_T={k - 1})")


def run_plan_only(sol, n, capacity, unsafe, T):
    """Só verifica que river_crossing encontra um plano válido com <= T travessias
    (não exige provas de otimalidade, que podem ser muito difíceis)."""
    plan = sol.river_crossing(n, capacity, unsafe, T)
    assert plan is not False, f"river_crossing(T={T}) devolveu False, mas existe plano com <= {T} travessias"
    check_plan(n, capacity, unsafe, plan, max_len=T)
    return plan


def run_infeasible(sol, n, capacity, unsafe, T):
    assert_false(sol.river_crossing(n, capacity, unsafe, T), f"river_crossing(T={T})")
    assert_false(sol.min_crossings(n, capacity, unsafe, T), f"min_crossings(max_T={T})")


def run_expected(sol, n, capacity, unsafe, k, T_infeasible=21, **kw):
    if k is None:
        run_infeasible(sol, n, capacity, unsafe, T_infeasible)
    else:
        run_feasible(sol, n, capacity, unsafe, k, **kw)


# ==========================================================================
# 0. Testes ao próprio verificador (não usam o código a testar)
# ==========================================================================

WGC = (4, 2, [(1, 2), (2, 3)])


def test_checker_accepts_statement_plans():
    n, cap, U = WGC
    assert check_plan(n, cap, U, [[2], [], [1], [2], [3], [], [2]]) == 7
    assert check_plan(n, cap, U, [[2], [], [3], [2], [1], [], [2]]) == 7
    assert check_plan(n, cap, U, [{2}, set(), (1,), [2], [3], [], [2]]) == 7


@pytest.mark.parametrize("bad", [
    [[1], [], [2], [1], [3], [], [1]],      # deixa cabra e couve sozinhas
    [[2], [], [1, 3], [], [2]],             # excede a capacidade
    [[2], [], [1], [], [3], [], [2]],       # leva o lobo e deixa-o com a cabra
    [[2], [2], [2]],                        # termina com lobo e couve à esquerda
    [[2], [], [1], [2], [3], [], [0]],      # lista o agricultor
    [[2], [], [1], [2], [3], [1], [2]],     # traz o lobo de volta e termina com ele à esquerda
    [[2], [], [4], [2], [3], [], [2]],      # item 4 não existe (n = 4)
    [[2], [], [1], [2], [3], [], [2], []],  # mais uma travessia: termina com o agricultor à esquerda
])
def test_checker_rejects_invalid_plans(bad):
    n, cap, U = WGC
    with pytest.raises(AssertionError):
        check_plan(n, cap, U, bad)


def test_reference_bfs_known_values():
    assert bfs_min(*WGC) == 7
    assert bfs_min(4, 3, [(1, 2), (2, 3)]) == 3
    assert bfs_min(1, 1, []) == 1
    assert bfs_min(3, 1, []) is None
    assert bfs_min(5, 2, star_graph(4)) is None   # K_{1,3} com c = 1: classe dois


# ==========================================================================
# 1. Enunciado: lobo, cabra e couve
# ==========================================================================

def test_statement_example(sol):
    n, cap, U = WGC
    plan = sol.river_crossing(n, cap, U, 7)
    assert plan is not False
    check_plan(n, cap, U, plan, max_len=7)


def test_statement_full(sol):
    n, cap, U = WGC
    run_feasible(sol, n, cap, U, 7)


@pytest.mark.parametrize("T", [0, 1, 2, 3, 4, 5, 6])
def test_statement_too_short(sol, T):
    n, cap, U = WGC
    assert_false(sol.river_crossing(n, cap, U, T), f"river_crossing(T={T})")
    assert_false(sol.min_crossings(n, cap, U, T), f"min_crossings(max_T={T})")


@pytest.mark.parametrize("T", [7, 8, 9, 10, 15, 30, 101])
def test_statement_long_horizon(sol, T):
    n, cap, U = WGC
    plan = sol.river_crossing(n, cap, U, T)
    assert plan is not False
    check_plan(n, cap, U, plan, max_len=T)
    k, plan = unpack_min(sol.min_crossings(n, cap, U, T), f"min_crossings(max_T={T})")
    assert k == 7
    check_plan(n, cap, U, plan, max_len=7)


@pytest.mark.parametrize("U", [
    [(2, 1), (3, 2)],                      # pares por ordem inversa
    [(1, 2), (2, 3), (1, 2), (3, 2)],      # pares repetidos
])
def test_statement_unsafe_format_variants(sol, U):
    run_feasible(sol, 4, 2, U, 7)


def test_statement_bigger_boat(sol):
    # Com o agricultor e mais 2 itens: leva cabra e lobo, traz a cabra, leva cabra e couve.
    run_feasible(sol, 4, 3, [(1, 2), (2, 3)], 3)


def test_statement_relabelled(sol):
    # Mesmo puzzle com outra numeração: a "cabra" é o item 3.
    run_feasible(sol, 4, 2, [(1, 3), (2, 3)], 7)


# ==========================================================================
# 2. Casos limite
# ==========================================================================

def test_only_farmer(sol):
    for cap in (1, 2, 5):
        plan = sol.river_crossing(1, cap, [], 1)
        assert plan is not False
        check_plan(1, cap, [], plan, max_len=1)
        assert len(plan) == 1
        k, plan = unpack_min(sol.min_crossings(1, cap, [], 10), "min_crossings")
        assert k == 1
        check_plan(1, cap, [], plan)
    assert_false(sol.river_crossing(1, 1, [], 0), "river_crossing(T=0)")
    assert_false(sol.min_crossings(1, 1, [], 0), "min_crossings(max_T=0)")
    plan = sol.river_crossing(1, 1, [], 2)  # T par
    assert plan is not False
    check_plan(1, 1, [], plan, max_len=2)


def test_T_zero(sol):
    for n, cap, U in [WGC, (2, 2, []), (5, 5, [])]:
        assert_false(sol.river_crossing(n, cap, U, 0), "river_crossing(T=0)")
        assert_false(sol.min_crossings(n, cap, U, 0), "min_crossings(max_T=0)")


@pytest.mark.parametrize("n", [2, 3, 5, 8])
def test_capacity_one_impossible(sol, n):
    # Só cabe o agricultor: nenhuma carga pode atravessar.
    run_infeasible(sol, n, 1, [], 15)


@pytest.mark.parametrize("n,cap", [(2, 2), (3, 3), (5, 5), (6, 9), (8, 8)])
def test_everything_fits(sol, n, cap):
    # T3: tudo de uma vez, mesmo com todos os pares inseguros.
    U = complete_graph(n - 1)
    run_feasible(sol, n, cap, U, 1)


@pytest.mark.parametrize("n,cap", [(2, 2), (3, 2), (5, 2), (5, 3), (7, 3), (9, 4), (10, 2)])
def test_no_unsafe_pairs(sol, n, cap):
    # T1 é atingido quando não há pares inseguros.
    run_feasible(sol, n, cap, [], k_lower_bound(n, cap))


def test_max_T_just_below_and_at_minimum(sol):
    n, cap, U = WGC
    assert_false(sol.min_crossings(n, cap, U, 5), "min_crossings(max_T=5)")
    assert_false(sol.min_crossings(n, cap, U, 6), "min_crossings(max_T=6)")
    k, plan = unpack_min(sol.min_crossings(n, cap, U, 7), "min_crossings(max_T=7)")
    assert k == 7
    check_plan(n, cap, U, plan, max_len=7)


def test_unsafe_pair_already_avoided_by_capacity(sol):
    # Par inseguro entre dois itens; o barco leva os dois juntos.
    run_feasible(sol, 3, 3, [(1, 2)], 1)
    # Barco só leva um: leva 1, volta, leva 2 (nunca ficam sozinhos juntos).
    run_feasible(sol, 3, 2, [(1, 2)], 3)


# ==========================================================================
# 3. Famílias clássicas, pequenas (BFS exaustivo durante o teste)
# ==========================================================================

SMALL_FAMILY_CASES = []
for _m in range(1, 7):
    for _fam in ("path", "cycle", "star", "complete", "empty"):
        for _cap in range(1, _m + 3):
            SMALL_FAMILY_CASES.append((_fam, _m, _cap))
for _M in range(1, 4):
    for _cap in range(1, 2 * _M + 3):
        SMALL_FAMILY_CASES.append(("matching", _M, _cap))
for _t in (1, 2):
    for _cap in range(1, 3 * _t + 3):
        SMALL_FAMILY_CASES.append(("triangles", _t, _cap))


@pytest.mark.parametrize("fam,size,cap", SMALL_FAMILY_CASES,
                         ids=[f"{f}{s}-cap{c}" for f, s, c in SMALL_FAMILY_CASES])
def test_small_families_vs_bfs(sol, fam, size, cap):
    U = GRAPHS[fam](size)
    m = {"matching": 2 * size, "triangles": 3 * size}.get(fam, size)
    n = m + 1
    k = bfs_min(n, cap, U)
    run_expected(sol, n, cap, U, k, T_infeasible=2 * n + 7)


# ==========================================================================
# 4. Instâncias aleatórias pequenas (BFS exaustivo durante o teste)
# ==========================================================================

def _random_small_cases(count=80, seed=2026):
    rng = random.Random(seed)
    cases = []
    for idx in range(count):
        n = rng.randint(1, 9)
        cap = rng.randint(1, 5)
        p = rng.choice([0.0, 0.15, 0.3, 0.5, 0.8])
        U = random_graph(n - 1, p, 1000 + idx)
        cases.append((n, cap, U))
    return cases


RANDOM_SMALL = _random_small_cases()


@pytest.mark.parametrize("n,cap,U", RANDOM_SMALL,
                         ids=[f"r{i}-n{n}-cap{c}-u{len(U)}" for i, (n, c, U) in enumerate(RANDOM_SMALL)])
def test_random_small_vs_bfs(sol, n, cap, U):
    k = bfs_min(n, cap, U)
    run_expected(sol, n, cap, U, k, T_infeasible=2 * n + 7)


# ==========================================================================
# 5. Instâncias médias (n = 9..16) — mínimos pré-calculados por BFS exaustivo
#    O 3.º campo é o grafo; tau = cobertura de vértices mínima.
#    capacity = tau  -> c = tau - 1 < tau: impossível (T2).
# ==========================================================================

MEDIUM = [
    # (n, capacity, grafo, mínimo)
    (9, 3, ("random", 8, 0.25, 101), None),     # tau=3
    (9, 4, ("random", 8, 0.25, 101), 7),
    (9, 5, ("random", 8, 0.25, 101), 3),
    (10, 3, ("random", 9, 0.3, 102), None),     # tau=3
    (10, 4, ("random", 9, 0.3, 102), 7),
    (10, 5, ("random", 9, 0.3, 102), 5),
    (11, 5, ("random", 10, 0.25, 103), None),   # tau=5
    (11, 6, ("random", 10, 0.25, 103), 5),
    (11, 7, ("random", 10, 0.25, 103), 3),
    (11, 5, ("random", 10, 0.4, 104), None),    # tau=5
    (11, 6, ("random", 10, 0.4, 104), 7),
    (11, 7, ("random", 10, 0.4, 104), 3),
    (12, 3, ("random", 11, 0.2, 105), None),    # tau=3
    (12, 4, ("random", 11, 0.2, 105), 9),
    (12, 5, ("random", 11, 0.2, 105), 5),
    (13, 7, ("random", 12, 0.3, 106), None),    # tau=7
    (13, 8, ("random", 12, 0.3, 106), 5),
    (13, 9, ("random", 12, 0.3, 106), 3),
    (13, 4, ("random", 12, 0.15, 107), None),   # tau=4
    (13, 5, ("random", 12, 0.15, 107), 5),
    (13, 6, ("random", 12, 0.15, 107), 5),
    (14, 6, ("random", 13, 0.25, 108), None),   # tau=6
    (14, 7, ("random", 13, 0.25, 108), 7),
    (14, 8, ("random", 13, 0.25, 108), 5),
    (16, 9, ("random", 15, 0.2, 201), 5),
    (16, 10, ("random", 15, 0.2, 201), 3),
    (16, 7, ("random", 15, 0.12, 202), 5),
    (16, 8, ("random", 15, 0.12, 202), 5),
    (8, 3, ("path", 7), None),                  # tau=3
    (8, 4, ("path", 7), 7),
    (8, 5, ("path", 7), 3),
    (10, 4, ("path", 9), None),                 # tau=4
    (10, 5, ("path", 9), 7),
    (10, 6, ("path", 9), 3),
    (9, 2, ("star", 8), None),                  # K_{1,7}: classe dois, c=1 não chega
    (9, 3, ("star", 8), 13),
    (11, 2, ("star", 10), None),
    (11, 3, ("star", 10), 17),
    (10, 5, ("cycle", 9), None),                # tau=5
    (10, 6, ("cycle", 9), 3),
    (10, 7, ("cycle", 9), 3),
    (12, 6, ("cycle", 11), None),               # tau=6
    (12, 7, ("cycle", 11), 3),
    (12, 8, ("cycle", 11), 3),
]


def make_graph(spec):
    if spec[0] == "random":
        _, m, p, seed = spec
        return random_graph(m, p, seed)
    return GRAPHS[spec[0]](spec[1])


@pytest.mark.parametrize("n,cap,spec,k", MEDIUM,
                         ids=[f"{s[0]}{s[1]}-n{n}-cap{c}" + (f"-s{s[3]}" if s[0] == "random" else "")
                              for n, c, s, k in MEDIUM])
def test_medium(sol, n, cap, spec, k):
    run_expected(sol, n, cap, make_graph(spec), k, T_infeasible=25)


# ==========================================================================
# 6. Instâncias grandes (n = 20..101)
# ==========================================================================

# 6a. Resultados demonstrados (T1-T5) e estrelas (BFS exato com simetria:
#     as folhas são indistinguíveis, o estado é (agricultor, centro, nº de folhas
#     à direita); validado contra o BFS completo para m <= 8).
LARGE_EXACT = [
    # (descrição, n, capacity, U, mínimo, T para o caso impossível)
    ("complete40-c39 (T5)",   41, 40, complete_graph(40), 3, None),
    ("complete40-c38 (T2)",   41, 39, complete_graph(40), None, 11),
    ("complete40-c40 (T3)",   41, 41, complete_graph(40), 1, None),
    ("matching20-c20 (T4)",   41, 21, matching_graph(20), 3, None),
    ("matching20-c19 (T2)",   41, 20, matching_graph(20), None, 11),
    ("cycle40-c20 (T4)",      41, 21, cycle_graph(40), 3, None),
    ("cycle40-c19 (T2)",      41, 20, cycle_graph(40), None, 11),
    ("path40-c20 (T4)",       41, 21, path_graph(40), 3, None),
    ("star20-c1 (classe 2)",  21, 2, star_graph(20), None, 41),
]


@large
@pytest.mark.parametrize("desc,n,cap,U,k,T_inf", LARGE_EXACT, ids=[d for d, *_ in LARGE_EXACT])
def test_large_exact(sol, desc, n, cap, U, k, T_inf):
    if k is None:
        run_infeasible(sol, n, cap, U, T_inf)
    else:
        run_feasible(sol, n, cap, U, k, slack=4, check_even=False)


# Instâncias muito simétricas: só se exige que river_crossing encontre um plano
# (o mínimo é conhecido, mas provar a otimalidade fica para o escalão stress).
LARGE_PLAN_ONLY = [
    # (descrição, n, capacity, U, T)  — T = mínimo exato
    ("star20-c2 (mínimo 37)",   21, 3, star_graph(20), 37),
    ("star20-c4 (mínimo 13)",   21, 5, star_graph(20), 13),
    ("empty20-c1 (mínimo 39)",  21, 2, [], 39),
    ("empty40-c3 (mínimo 27)",  41, 4, [], 27),
    ("empty30-c2 (mínimo 29)",  31, 3, [], 29),
]


@large
@pytest.mark.parametrize("desc,n,cap,U,T", LARGE_PLAN_ONLY, ids=[d for d, *_ in LARGE_PLAN_ONLY])
def test_large_plan_only(sol, desc, n, cap, U, T):
    plan = run_plan_only(sol, n, cap, U, T)
    assert len(plan) == T, f"o mínimo é {T}, logo um plano com <= {T} travessias tem exatamente {T}"


# 6b. Caminhos ímpares e grafos aleatórios: mínimos obtidos com um solucionador
#     de referência independente (codificação própria, validada contra BFS
#     exaustivo em centenas de instâncias com n <= 16). Os casos impossíveis
#     (capacity = tau, isto é, c = tau - 1) são garantidos por T2.
LARGE_REF = [
    # (n, capacity, grafo, mínimo)
    (26, 12, ("path", 25), None),               # tau=12
    (26, 13, ("path", 25), 7),
    (26, 14, ("path", 25), 3),
    (42, 20, ("path", 41), None),               # tau=20
    (42, 21, ("path", 41), 7),
    (42, 22, ("path", 41), 3),
    (42, 22, ("cycle", 41), 3),                 # tau=21
    (42, 21, ("cycle", 41), None),
    (31, 13, ("random", 30, 0.1, 301), None),   # tau=13
    (31, 14, ("random", 30, 0.1, 301), 7),
    (31, 15, ("random", 30, 0.1, 301), 5),
    (31, 18, ("random", 30, 0.2, 302), None),   # tau=18
    (31, 19, ("random", 30, 0.2, 302), 5),
    (31, 20, ("random", 30, 0.2, 302), 3),
    (41, 19, ("random", 40, 0.08, 303), None),  # tau=19
    (41, 20, ("random", 40, 0.08, 303), 5),
    (41, 21, ("random", 40, 0.08, 303), 5),
    (41, 25, ("random", 40, 0.15, 304), None),  # tau=25
    (41, 26, ("random", 40, 0.15, 304), 5),
    (41, 27, ("random", 40, 0.15, 304), 5),
    (51, 18, ("random", 50, 0.05, 305), None),  # tau=18
    (51, 19, ("random", 50, 0.05, 305), 7),
    (51, 20, ("random", 50, 0.05, 305), 7),
    (61, 37, ("random", 60, 0.1, 306), None),   # tau=37
    (61, 38, ("random", 60, 0.1, 306), 5),
    (61, 39, ("random", 60, 0.1, 306), 5),
]


@large
@pytest.mark.parametrize("n,cap,spec,k", LARGE_REF,
                         ids=[f"{s[0]}{s[1]}-n{n}-cap{c}" + (f"-s{s[3]}" if s[0] == "random" else "")
                              for n, c, s, k in LARGE_REF])
def test_large_reference(sol, n, cap, spec, k):
    U = make_graph(spec)
    if k is None:
        run_infeasible(sol, n, cap, U, 9)
    else:
        run_feasible(sol, n, cap, U, k, slack=4, check_even=False)


# ==========================================================================
# 7. Instâncias extremamente grandes (RUN_EXTREME=1)
#    Resultados demonstrados (T2-T6) ou BFS exato com simetria.
# ==========================================================================

EXTREME_EXACT = [
    # (descrição, n, capacity, U, mínimo, T para o caso impossível)
    ("complete300-c299 (T5), |U|=44850",  301, 300, complete_graph(300), 3, None),
    ("complete300-c298 (T2), |U|=44850",  301, 299, complete_graph(300), None, 5),
    ("complete300-c300 (T3), |U|=44850",  301, 301, complete_graph(300), 1, None),
    ("matching250-c250 (T4)",             501, 251, matching_graph(250), 3, None),
    ("matching250-c249 (T2)",             501, 250, matching_graph(250), None, 5),
    ("cycle400-c200 (T4)",                401, 201, cycle_graph(400), 3, None),
    ("cycle400-c199 (T2)",                401, 200, cycle_graph(400), None, 5),
    ("triangles100-c199 (T2, tau=200)",   301, 200, triangles_graph(100), None, 5),
]


@extreme
@pytest.mark.parametrize("desc,n,cap,U,k,T_inf", EXTREME_EXACT, ids=[d for d, *_ in EXTREME_EXACT])
def test_extreme_exact(sol, desc, n, cap, U, k, T_inf):
    if k is None:
        run_infeasible(sol, n, cap, U, T_inf)
    else:
        run_feasible(sol, n, cap, U, k, slack=2, check_even=False)


EXTREME_PLAN_ONLY = [
    # (descrição, n, capacity, U, T, mínimo exato ou None se só se conhece um majorante)
    ("star30-c2, T=57 (mínimo 57)",                31, 3, star_graph(30), 57, 57),
    ("empty100-c3, T=85 (mínimo 65)",             101, 4, [], 85, 65),
    ("random200 tau=106, c=116, T=19 (T6)",       201, 117, random_graph(200, 0.02, 401), 19, None),
]


@extreme
@pytest.mark.parametrize("desc,n,cap,U,T,k", EXTREME_PLAN_ONLY, ids=[d for d, *_ in EXTREME_PLAN_ONLY])
def test_extreme_plan_only(sol, desc, n, cap, U, T, k):
    if desc.startswith("random200"):
        assert len(U) == 404, "o gerador aleatório não reproduziu o grafo esperado"
    plan = run_plan_only(sol, n, cap, U, T)
    if k is not None:
        assert len(plan) >= k, f"plano com {len(plan)} travessias, abaixo do mínimo demonstrado {k}"


# ==========================================================================
# 8. Stress (RUN_STRESS=1): provas de otimalidade/impossibilidade muito difíceis
# ==========================================================================

STRESS_EXACT = [
    # (descrição, n, capacity, U, mínimo, T para o caso impossível)
    ("empty20-c1 (T1)",              21, 2, [], 39, None),
    ("empty100-c3 (T1)",            101, 4, [], 65, None),
    ("empty300-c1 (T1), T=597",     301, 2, [], 597, None),
    ("empty600-c30 (T1)",           601, 31, [], 39, None),
    ("star20-c2",                    21, 3, star_graph(20), 37, None),
    ("star20-c4",                    21, 5, star_graph(20), 13, None),
    ("star30-c2",                    31, 3, star_graph(30), 57, None),
    ("star100-c2, T=197",           101, 3, star_graph(100), 197, None),
    ("random200 tau=106, c=105 (T2)", 201, 106, random_graph(200, 0.02, 401), None, 5),
]


@stress
@pytest.mark.parametrize("desc,n,cap,U,k,T_inf", STRESS_EXACT, ids=[d for d, *_ in STRESS_EXACT])
def test_stress_exact(sol, desc, n, cap, U, k, T_inf):
    if k is None:
        run_infeasible(sol, n, cap, U, T_inf)
    else:
        run_feasible(sol, n, cap, U, k, slack=2, check_even=False)


@stress
def test_stress_random200_min(sol):
    """tau = 106 (otimização exata); c = 116 = tau + 10, logo T6 garante plano com <= 19."""
    m, tau, cap = 200, 106, 117
    n = m + 1
    U = random_graph(m, 0.02, 401)
    assert len(U) == 404
    ub = 2 * math.ceil((m - tau) / (cap - 1 - tau)) - 1
    assert ub == 19
    k, plan = unpack_min(sol.min_crossings(n, cap, U, ub), f"min_crossings(max_T={ub})")
    assert k_lower_bound(n, cap) <= k <= ub
    check_plan(n, cap, U, plan, max_len=k)
    assert len(plan) == k


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
