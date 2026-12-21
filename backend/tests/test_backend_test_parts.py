"""The backend tests run in parts side by side (backend-tests.yml); no test may be lost or run twice by the split."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("backend_test_parts", ROOT / "scripts" / "ci" / "backend_test_parts.py")
parts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parts)

WORKFLOW = (ROOT / ".github" / "workflows" / "backend-tests.yml").read_text(encoding="utf-8")


def _total():
    import re
    return int(re.search(r"^\s+PARTS:\s*(\d+)\s*$", WORKFLOW, re.M).group(1))


def test_every_test_file_is_in_exactly_one_part():
    files = parts.test_files()
    assert "tests/test_backend_test_parts.py" in files and "tests/run_rigorous_e2e.py" not in files
    on_disk = {p.relative_to(ROOT / "backend").as_posix() for p in (ROOT / "backend" / "tests").rglob("test_*.py")}
    assert on_disk <= set(files)
    for total in (1, 2, _total(), 7):
        lists = parts.split(files, parts.weights(files), total)
        seen = [f for p in lists for f in p]
        assert len(lists) == total and sorted(seen) == files and len(seen) == len(set(seen))
        assert all(p == sorted(p) for p in lists)


def test_the_workflow_runs_all_parts():
    total = _total()
    assert total >= 2
    assert parts.check_problems(total) == []
    # a matrix that leaves a part out, or another total, is found
    fewer = WORKFLOW.replace("part: [1, 2, 3, 4]", "part: [1, 2, 3]")
    assert fewer != WORKFLOW and parts.workflow_problems(total, fewer)
    assert parts.workflow_problems(total + 1, WORKFLOW)
    # the tests are run from the lists of this script, with the same total in both kinds of run
    assert WORKFLOW.count("backend_test_parts.py list ${{ matrix.part }} $PARTS") == 2


def test_split_is_the_same_every_time_and_even():
    files = [f"tests/test_{i:03}.py" for i in range(40)]
    weight = {f: float(1 + (i * 7) % 13) for i, f in enumerate(files)}
    weight["tests/test_005.py"] = 60.0
    a = parts.split(files, weight, 4)
    assert a == parts.split(list(reversed(files)), weight, 4)
    loads = [sum(weight[f] for f in p) for p in a]
    assert max(loads) - min(loads) <= 13


def test_weights_from_measured_seconds_and_without():
    files = ["tests/a_test.py", "tests/test_b.py", "tests/test_c.py"]
    w = parts.weights(files, {"tests/a_test.py": 2.0, "tests/test_b.py": 10.0, "tests/gone.py": 99.0})
    assert w == {"tests/a_test.py": 2.0, "tests/test_b.py": 10.0, "tests/test_c.py": 6.0}
    own = parts.weights(["tests/test_backend_test_parts.py"], {})
    assert own["tests/test_backend_test_parts.py"] >= 5


def test_a_test_pytest_finds_outside_the_parts_is_reported():
    files = ["tests/test_a.py", "tests/test_b.py"]
    even = {f: 1.0 for f in files}
    ids = "tests/test_a.py::test_x\ntest_b.py::TestK::test_y[1]\n2 tests collected in 0.1s\n"
    assert parts.check_problems(2, ids, files, even, WORKFLOW.replace("[1, 2, 3, 4]", "[1, 2]").replace("PARTS: 4", "PARTS: 2")) == []
    found = parts.check_problems(_total(), ids + "tests/sub/test_new.py::test_z\n", files, even)
    assert found == ["pytest found tests in tests/sub/test_new.py, which is in no part"]
    assert "pytest listed no tests" in parts.check_problems(_total(), "no tests collected\n", files, even)


def test_seconds_per_file_from_a_report(tmp_path):
    report = tmp_path / "r.xml"
    report.write_text(
        '<testsuites><testsuite>'
        '<testcase classname="tests.test_a" name="test_x" time="1.25"/>'
        '<testcase classname="tests.test_a.TestK" name="test_y" time="0.5"/>'
        '<testcase classname="test_b" name="test_z" time="3"/>'
        '<testcase classname="other" name="t" time="9"/>'
        '</testsuite></testsuites>', encoding="utf-8")
    got = parts.seconds_per_file([report], ["tests/test_a.py", "tests/test_b.py"])
    assert got == {"tests/test_a.py": 1.8, "tests/test_b.py": 3.0}
