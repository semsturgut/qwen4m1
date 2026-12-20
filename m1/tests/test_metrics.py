"""Small CPU-only checks for benchmark math and log parsing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from bench import cases
from summarize import summarize
from sync import summarize as timings


class Metrics(TestCase):
    def test_expert_comparison(self):
        suite = list(cases("experts"))
        speed = list(cases("speed"))
        self.assertEqual(suite[0], speed[0])
        self.assertEqual([row[:2] for row in suite[1:7]], [row[:2] for row in speed[1:]])
        self.assertEqual([limit for _, _, limit in suite[1:]], [96] * 6 + [512, 512])
        self.assertEqual([name for name, _, _ in suite[-2:]], ["code", "sql"])

    def test_overlapping_gpu_work(self):
        stats = timings(["ignored", "qwen4m1 sync 3 0.4 0.3 0.6", "qwen4m1 sync 1 0.4 0.1 0.2"])
        self.assertEqual(stats, dict(samples=4, resume_us=200, after_both_us=100, host_after_gpu_us=200))
        with self.assertRaises(ValueError):
            timings(["qwen4m1 sync 1 0.4 0.5 0.1"])

    def test_pooled_rate_and_cache(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "results.csv"
            header = "engine,case,input,output,cached,ttft_ms,decode_tps\n"
            rows = "".join(f"test,{i},48,96,0,{500+i},{10 if i < 3 else 30}\n" for i in range(6))
            path.write_text(header + rows)
            _, pooled, med, ttft, missing = summarize(path)
            self.assertAlmostEqual(pooled, 15)
            self.assertEqual((med, ttft, missing), (20, 502.5, 0))
            for bad in (rows.replace(",96,0,", ",96,1,"), rows.splitlines()[0], rows.replace(",96,", ",64,")):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    summarize(path)


if __name__ == "__main__":
    main()
