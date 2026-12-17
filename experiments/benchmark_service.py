from statistics import median
from time import perf_counter

from backend.service import SearchService

s = perf_counter()
service = SearchService()
init = perf_counter() - s
s = perf_counter()
service.search("вершины графа", 11)
first = perf_counter() - s
times = []
for i in range(1000):
    s = perf_counter()
    service.search("вершины графа", 11)
    times.append(1000 * (perf_counter() - s))
print(init * 1000, first * 1000, median(times))
