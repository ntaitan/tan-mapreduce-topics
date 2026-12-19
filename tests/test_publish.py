"""Temporary local directories simulate the HDFS CLI. No cluster is contacted."""
import shutil
from feature_fixture import SampleCase
from src.features.svd import reduce_sample
from src.features.tfidf import build
from src.storage.publish import BASE, publish, validate


class FakeFS:
    def __init__(self, root):
        self.root = root

    def path(self, name):
        return self.root / name.lstrip("/")

    def exists(self, name):
        return self.path(name).exists()

    def run(self, op, *args):
        if op == "-mkdir":
            self.path(args[-1]).mkdir(parents=True, exist_ok=args[0] == "-p")
        elif op == "-put":
            for path in args[:-1]:
                shutil.copyfile(path, self.path(args[-1]) / path.name)
        elif op == "-get":
            shutil.copytree(self.path(args[0]), args[1])
        elif op == "-mv":
            self.path(args[0]).rename(self.path(args[1]))
        else:
            raise AssertionError(op)


class TestPublish(SampleCase):
    def setUp(self):
        super().setUp()
        build(self.folder, self.tf, 20)
        reduce_sample(self.folder, self.ready, 20, 8)

    def test_corruption(self):
        (self.ready / "vectors.tsv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "File changed"):
            validate(self.ready, 8)

    def test_roundtrip_and_no_overwrite(self):
        from contextlib import redirect_stdout
        from io import StringIO
        fs = FakeFS(self.folder / "mock")
        hashes = validate(self.ready, 8)
        with redirect_stdout(StringIO()):
            publish(self.ready, "pilot", fs, hashes)
            publish(self.ready, "pilot", fs, hashes)
            remote = fs.path(BASE + "/pilot/clean.jsonl")
            remote.write_text("unexpected")
            with self.assertRaisesRegex(ValueError, "Different bytes"):
                publish(self.ready, "pilot", fs, hashes)
            self.assertEqual(remote.read_text(), "unexpected")
