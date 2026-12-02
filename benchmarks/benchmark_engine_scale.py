"""Isolated synthetic scale benchmark for one retrieval engine per process."""
# ruff: noqa: I001
from __future__ import annotations

import argparse
import gc
import json
import platform
import resource
import statistics
import time
import tracemalloc

from historypy import (
    BM25SearchIndex,
    DatasetSearchIndex,
    HistoricalDataset,
    HistoricalPerson,
    HybridSearchIndex,
    __version__,
    search_dataset,
)



def build_dataset(count):
    people=tuple(HistoricalPerson(id=f"bench-person-{i:09d}",name=f"Research Subject {i % 1000:03d}",
        occupations=("merchant","scholar") if i%997==0 else ("administrator",),
        description=f"ArchiveProbe {'Bengal' if i%991==0 else 'Europe'} {'RareMarker' if i%997==0 else 'ordinary'} period-{i%40} region-{i%25}") for i in range(count))
    data=HistoricalDataset(people=people); data.require_valid(); return data

def peak_extra(operation):
    gc.collect(); tracemalloc.start()
    try:
        base,_=tracemalloc.get_traced_memory(); tracemalloc.reset_peak(); operation()
        _,peak=tracemalloc.get_traced_memory(); return round(max(0,peak-base)/1048576,3)
    finally: tracemalloc.stop()

def peak_rss():
    v=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(v/(1048576 if platform.system()=="Darwin" else 1024),3)

def pct(vals,p):
    a=sorted(vals); return round(a[min(len(a)-1,int((len(a)-1)*p))],4)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=int,choices=(100000,1000000),required=True)
    p.add_argument("--engine",choices=("linear","trigram","bm25","hybrid"),required=True)
    p.add_argument("--repeat",type=int,default=7); p.add_argument("--limit",type=int,default=100)
    a=p.parse_args()
    if a.repeat<3 or a.limit<1: p.error("--repeat >= 3 and --limit > 0 required")
    t=time.perf_counter(); data=build_dataset(a.records); dataset_ms=(time.perf_counter()-t)*1000
    index=None; build_ms=0.0; extra=0.0
    if a.engine!="linear":
        def build():
            nonlocal index
            if a.engine=="trigram": index=DatasetSearchIndex.build(data)
            elif a.engine=="bm25": index=BM25SearchIndex.build(data)
            else: index=HybridSearchIndex(DatasetSearchIndex.build(data),BM25SearchIndex.build(data))
        extra=peak_extra(build)
        index=None
        gc.collect()
        t=time.perf_counter(); build(); build_ms=(time.perf_counter()-t)*1000
    queries=("ArchiveProbe RareMarker","ArchiveProbe Bengal","period-17","Research Subject 500")
    def search(q): return search_dataset(data,q,limit=a.limit) if a.engine=="linear" else index.search(q,limit=a.limit)
    timings=[]; details=[]
    for q in queries:
        search(q); runs=[]
        for _ in range(a.repeat):
            t=time.perf_counter(); hits=search(q); runs.append((time.perf_counter()-t)*1000)
        if not hits:
            raise RuntimeError(f"benchmark fixture produced no results for query: {q}")
        timings.extend(runs); details.append({"query":q,"result_count":len(hits),"top_ids":[h.record_id for h in hits[:10]]})
    print(json.dumps({"benchmark":"historypy-isolated-retrieval-engine-scale","version":__version__,
      "python":platform.python_version(),"platform":platform.platform(),"engine":a.engine,
      "synthetic_records":a.records,"repeat_per_query":a.repeat,"top_k":a.limit,
      "dataset_build_ms":round(dataset_ms,3),"index_build_ms":round(build_ms,3),
      "index_build_peak_additional_python_mib":extra,
      "query_latency_ms":{"p50":pct(timings,.5),"p95":pct(timings,.95),"p99":pct(timings,.99),"mean":round(statistics.mean(timings),4)},
      "process_peak_rss_mib":peak_rss(),"queries":details,
      "scope":"Synthetic stress fixture only; not historical relevance or truth."},indent=2,sort_keys=True))
if __name__=="__main__": main()
