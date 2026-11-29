# Benchmarks

The benchmark suite measures application construction for the retained
foundation. Results are informational and have no timing threshold.

Run it with:

```sh
make benchmark
```

The command writes `benchmark-results/results.json` with measured timings,
host details, Python version, and installed dependency versions. Do not infer
scalability or performance improvements from one machine or run. Add a new
benchmark only when implemented behavior raises a concrete performance
question.
