"""What the plugin needs of a machine (0.10.1: NEEDS, the needs plan's rows, liminal-libs 1.103.0): the WSL base's
rows (Windows, its build, the three virtualization rows; the internet and a desktop as parts), then its own processor,
required, and its install's room, a part, each held to the `architectures` and `space_gb` its install check reads (M4),
so the check and the needs never disagree. The base's NEEDS is read through getattr alone (by ast here: a plain
WslDistribution.NEEDS would fail to load on a library before 1.103.0). Judged against the library's recorded machines
once it has them; nothing of this machine is read."""
from __future__ import annotations

import ast
import copy
import inspect

import pytest

import plugin_platform_wsl_gentoo as module
from liminal_libs.machines.wsl import WslDistribution
from plugin_platform_wsl_gentoo import WslGentooPlugin

OWN = [("architecture", "x86-64", "required"), ("disk", ">= 20 GiB", "part")]
# the processors' names its install check compares (platform.machine's), in the needs' words
WORDS = {"AMD64": "x86-64", "x86_64": "x86-64", "ARM64": "arm64", "aarch64": "arm64"}


def own_rows():
    base = getattr(WslDistribution, "NEEDS", ())
    return [r for r in WslGentooPlugin.NEEDS if r not in base]


def test_the_bases_needs_are_read_through_getattr_alone():
    tree = ast.parse(inspect.getsource(module))
    assert [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "NEEDS"] == []
    read = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "getattr"
            and len(n.args) == 3 and isinstance(n.args[1], ast.Constant) and n.args[1].value == "NEEDS"]
    assert len(read) == 1 and read[0].args[0].id == "WslDistribution"
    assert isinstance(read[0].args[2], ast.Tuple) and not read[0].args[2].elts
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "NEEDS"]


def test_its_own_rows_after_the_bases():
    rows = own_rows()
    assert [(r[0], r[1], r[2]) for r in rows] == OWN
    assert all(len(r) == 4 and all(isinstance(x, str) and x for x in r) for r in rows)
    base = tuple(getattr(WslDistribution, "NEEDS", ()))
    assert tuple(WslGentooPlugin.NEEDS[:len(base)]) == base


def test_its_rows_held_to_what_its_install_check_reads_m4():
    said = {r[0]: r[1] for r in own_rows()}
    assert set(said["architecture"].split("|")) == {WORDS[a] for a in WslGentooPlugin.architectures}
    assert said["disk"] == f">= {WslGentooPlugin.space_gb:g} GiB"  # check() counts space_gb * 2**30


def test_the_librarys_own_check_of_them():
    needs = pytest.importorskip("liminal_libs.needs", reason="the library has no needs module yet (1.103.0)")
    assert needs.problems(WslGentooPlugin) == [] and needs.problems(module.MACHINE) == []
    assert {needs.normal_architecture(a) for a in WslGentooPlugin.architectures} == set(
        {r[0]: r[1] for r in own_rows()}["architecture"].split("|"))
    assert needs.size_of({r[0]: r[1] for r in own_rows()}["disk"]) == int(WslGentooPlugin.space_gb * 2**30)


def test_judged_against_the_recorded_machines():
    needs = pytest.importorskip("liminal_libs.needs", reason="the library has no needs module yet (1.103.0)")
    machines = pytest.importorskip("liminal_libs.needs_machines")
    rows = needs.declared(WslGentooPlugin)
    judged = {}
    for m in machines.names():
        a = needs.judge(rows, machines.facts_of(m))
        judged[m] = (a["met"], a["sort"])
    for m in ("this-pc", "windows-hyperv-off", "windows-11-home", "windows-server-hyperv", "windows-containers-on"):
        assert judged[m] == (True, ""), m
    assert judged["windows-firmware-off"] == (False, "moment")  # switched on in the firmware, it is met
    assert judged["windows-vm-no-nesting"][0] is None  # a VM's flags are not read: never hidden for it
    assert judged["windows-arm-hyperv-off"] == (False, "machine")  # the amd64 stage3 alone: nothing changes it
    for m in machines.LINUX:  # inside WSL too: Windows' own
        assert judged[m] == (False, "machine"), m


def test_its_room_a_part_said_alone():
    needs = pytest.importorskip("liminal_libs.needs", reason="the library has no needs module yet (1.103.0)")
    machines = pytest.importorskip("liminal_libs.needs_machines")
    from liminal_libs import facts

    raw = copy.deepcopy(machines.WINDOWS["this-pc"][1])
    raw["disk"] = {"free": 10 * 2**30, "path": "C:\\"}
    a = needs.judge(needs.declared(WslGentooPlugin), facts.parse_windows(raw))
    states = {r["attribute"]: r["state"] for r in a["rows"] if r["attribute"] in ("architecture", "disk")}
    how = {r["attribute"]: r["how"] for r in a["rows"]}
    assert a["met"] is True and states["disk"] == "unmet"  # a part: said, the plugin stays
    assert how["disk"] == "free space on C:\\"
