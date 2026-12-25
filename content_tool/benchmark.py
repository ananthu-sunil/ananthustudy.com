"""Measure projection and actual TypeScript discovery without writing test data to the site."""

import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from .inventory import encode
from .metadata import FIELDS, ROOT
from .publication import manifest, seal


def bench(n):
    rows = []
    for i in range(n):
        digest = hashlib.sha256(str(i).encode()).hexdigest()
        row = dict.fromkeys(FIELDS, "")
        row.update(
            id="r-" + digest[:24],
            checksum=digest,
            size=90000,
            pages=5,
            title="Synthetic QA " + str(i),
            board="kerala",
            streams="science",
            subject="physics",
            exam="annual",
            year=str(2017 + i % 10),
            session="session-" + str(i),
            medium="english",
            type="paper",
            publisher="QA",
            attribution="Internal QA",
            added="2026-01-01",
            updated="2026-01-01",
            verification="verified",
            rights="verified",
            evidence="isolated benchmark",
            status="approved",
            quality="searchable",
        )
        row["class"] = "plus-one" if i % 2 else "plus-two"
        row["seal"] = seal(row)
        rows.append(row)
    start = time.perf_counter()
    data = encode(manifest(rows))
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "data.json"
        file.write_bytes(data)
        elapsed = (time.perf_counter() - start) * 1000
        js = """import {discover} from './src/catalogue/filters.ts';import fs from 'node:fs';
        const text=fs.readFileSync(process.argv[1],'utf8'),start=performance.now(),rows=JSON.parse(text),parse=performance.now()-start;
        function measure(f){const times=[];for(let i=0;i<9;i++){let a=performance.now();discover(rows,f);times.push(performance.now()-a)}return times.sort((a,b)=>a-b)[4]}
        console.log(JSON.stringify([parse,measure({}),measure({q:'physics 2025'}),measure({class:'plus-one',year:'2025'})]))"""
        nums = json.loads(
            subprocess.check_output(
                ["node", "--input-type=module", "-e", js, str(file)], cwd=ROOT
            )
        )
        print(n, len(data), round(elapsed, 2), *[round(x, 2) for x in nums], flush=True)


if __name__ == "__main__":
    for size in [100, 1000, 5000, 10000]:
        bench(size)
