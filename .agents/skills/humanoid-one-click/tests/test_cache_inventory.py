import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/cache_inventory.py"
spec = importlib.util.spec_from_file_location("cache_inventory", SCRIPT)
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


class CacheTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.base = root
        self.state = root / "state"
        self.project = "P-01"
        self.owned = Path(self.call("prepare", "--project-id", self.project, "--parent", root)["root"])
        self.original = root / "adopted.png"
        self.original.write_bytes(b"verified-image")
        self.digest = hashlib.sha256(self.original.read_bytes()).hexdigest()
        self.manifest = root / "adopted.json"
        self.put(self.manifest, {"project_id": self.project, "assets": [
            {"asset_id": "A", "status": "approved", "final_image": {
                "path": self.original.name, "sha256": self.digest}}]})
        self.dep = root / "checkpoint.json"
        self.put(self.dep, {"active": str(self.original)})
        self.batch = root / "batch.json"
        self.source = self.owned / "returned.png"
        self.source.write_bytes(self.original.read_bytes())

    def put(self, p, obj):
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def call(self, cmd, *args):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), cmd, "--state",
                                 str(self.state), *map(str, args)], capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def register(self, paths=None, kind="output_copy", **changes):
        data = dict(project_id=self.project, writers_closed=True, dependency_records=[str(self.dep)],
                    consumers={name:"canonical" for name in cache.GUARDS},
                    files=[dict(path=str(p), kind=kind, asset_id="A", job_id="J-01") for p in
                           (paths or [self.source])])
        self.put(self.batch, dict(data, **changes))
        self.call("record", "--batch", self.batch)

    def reconcile(self, apply=True):
        return self.call("reconcile", "--manifest", self.manifest, *(["--apply"] if apply else []))

    def test_snapshot_and_readonly_repeat(self):
        self.register()
        ledger = self.state / cache.LEDGER
        before = ledger.read_bytes()
        self.assertEqual(self.reconcile(False)["counts"], {"ready":1})
        self.assertEqual(ledger.read_bytes(), before)
        self.assertTrue(self.source.is_file())
        self.assertEqual(self.reconcile()["removed_logical_bytes"], self.original.stat().st_size)
        self.assertFalse(self.source.exists())
        self.assertEqual(self.reconcile()["counts"], {"already_retired":1})
        self.assertEqual(self.call("resolve", "--path", self.source),
                         {"path":str(self.original), "sha256":self.digest, "asset_id":"A", "job_id":"J-01"})

    def test_unknown_in_use_and_foreign_files(self):
        self.register(kind="host_log")
        self.assertEqual(self.reconcile()["counts"], {"protected_kind":1})
        self.register(consumers={k:"original_required" for k in cache.GUARDS})
        self.assertEqual(self.reconcile()["counts"], {"original_required":1})
        self.register(writers_closed=False)
        self.assertEqual(self.reconcile()["counts"], {"open_dependencies":1})
        self.register(dependency_records=[])
        self.assertEqual(self.reconcile()["counts"], {"routing_unverified":1})
        self.register([self.original], kind="output_copy")
        self.assertIn("protected_or_unadopted", self.reconcile()["counts"])
        other = self.base / "not-ours.png"
        other.write_bytes(self.original.read_bytes())
        self.register([other])
        self.assertIn("outside_owned_cache", self.reconcile()["counts"])
        self.assertTrue(self.original.exists() and self.source.exists() and other.exists())

    def test_recheck_consumers_and_adopted_bytes(self):
        self.register()
        self.put(self.dep, {"references":[str(self.source)]})
        self.assertEqual(self.reconcile()["counts"], {"dependency_changed_or_live":1})
        self.register()
        self.assertEqual(self.reconcile()["counts"], {"dependency_changed_or_live":1})
        self.put(self.dep, {"references":[str(self.original)]})
        self.register()
        self.original.write_bytes(b"new-generation")
        self.assertEqual(self.reconcile()["counts"], {"canonical_changed":1})
        self.assertTrue(self.source.is_file())
        self.original.write_bytes(b"verified-image")
        self.source.write_bytes(b"different")
        self.register()
        self.assertEqual(self.reconcile()["counts"], {"different_bytes":1})

    def test_resumes_after_quarantine_before_unlink(self):
        from types import SimpleNamespace
        self.register()
        ledger = self.state / cache.LEDGER
        args = SimpleNamespace(manifest=self.manifest, details=False, apply=True)
        real = Path.unlink
        def interrupted(p,*a,**kw):
            if p.name.startswith(".retire-"):
                raise OSError("simulated interruption")
            return real(p,*a,**kw)
        with patch.object(Path, "unlink", interrupted), self.assertRaises(OSError):
            cache.reconcile(args, cache.read(ledger), ledger)
        self.assertFalse(self.source.exists())
        self.assertEqual(len(list(self.owned.glob(".retire-*"))), 1)
        self.assertEqual(self.reconcile()["removed_logical_bytes"], len(b"verified-image"))
        self.assertEqual(list(self.owned.glob(".retire-*")), [])
        self.assertEqual(self.call("resolve", "--path", self.source)["job_id"], "J-01")

    def test_directory_dependency_and_recreated_path_are_preserved(self):
        self.put(self.dep, {"input_folder": str(self.owned), "file": self.source.name})
        self.register()
        self.assertEqual(self.reconcile()["counts"], {"dependency_changed_or_live":1})
        self.put(self.dep, {"input": str(self.original)})
        self.register()
        self.reconcile()
        self.source.write_bytes(self.original.read_bytes())
        self.assertEqual(self.reconcile()["counts"], {"cache_path_reused":1})
        self.assertTrue(self.source.is_file())

    def test_two_writers_and_cross_project(self):
        files=[]
        for i in range(4):
            p=self.owned / f"{i}.png"
            p.write_bytes(self.original.read_bytes())
            self.register([p])
            b=self.base / f"b{i}.json"
            b.write_bytes(self.batch.read_bytes())
            files.append(b)
        # Start with a clean registry of this fixture's rows.
        ledger=self.state/cache.LEDGER
        reg=cache.read(ledger)
        reg["entries"]={}
        cache.write(ledger,reg)
        procs=[subprocess.Popen([sys.executable,"-B",str(SCRIPT),"record","--state",str(self.state),
                                 "--batch",str(b)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
               for b in files]
        for proc in procs:
            _,stderr=proc.communicate(timeout=20)
            self.assertEqual(proc.returncode,0,stderr)
        self.assertEqual(len(cache.read(ledger)["entries"]),4)
        self.put(self.manifest, {"project_id":"other","assets":[]})
        result=subprocess.run([sys.executable,"-B",str(SCRIPT),"reconcile","--state",str(self.state),
                               "--manifest",str(self.manifest),"--apply"],capture_output=True)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(len(list(self.owned.glob("*.png"))),5)


if __name__ == "__main__":
    unittest.main()
