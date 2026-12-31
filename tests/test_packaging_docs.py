import json
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
USING_MINDTHUS_CONDITIONAL_PRIMITIVES = (
    "frame-fitness-check.md",
    "entry-triage.md",
    "aspect-ownership.md",
    "decision-context-calibration.md",
    "whole-elephant-protocol.md",
    "expression-pressure-and-gates.md",
    "mpg-scalar-commitment-unpack.md",
    "root-cause-replacement.md",
)


def parse_frontmatter_mapping(text: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"frontmatter line is not a key/value pair: {raw_line!r}")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            raise ValueError(f"frontmatter key is empty: {raw_line!r}")
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        elif ": " in value:
            raise ValueError(
                "frontmatter values containing ': ' must be quoted for strict YAML compatibility: "
                f"{raw_line!r}"
            )
        parsed[key] = value
    return parsed


class PackagingDocsTests(unittest.TestCase):
    def test_generated_plugin_runtime_diagnostic_accepts_healthy_local_install(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "release"
            codex_home = root / "home"
            cache = codex_home / "plugins" / "cache" / "mindthus" / "mindthus" / "1.18.0"
            result = subprocess.run(
                [sys.executable, str(script), "--package", "plugins", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            shutil.copytree(out / "codex-plugin" / "mindthus", cache)
            codex_home.mkdir(exist_ok=True)
            (codex_home / "config.toml").write_text(
                "[marketplaces.mindthus]\n"
                "source_type = \"local\"\n"
                f"source = {json.dumps(str(out / 'codex-plugin'))}\n",
                encoding="utf-8",
            )
            diagnostic = subprocess.run(
                [
                    sys.executable,
                    str(cache / "scripts" / "log-mindthus-runtime.py"),
                    "--codex-home",
                    str(codex_home),
                    "--json",
                    "--strict",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)
            payload = json.loads(diagnostic.stdout)
            self.assertEqual(payload["summary"]["status"], "ok")
            self.assertEqual(
                Path(payload["locations"]["marketplace"]["root"]),
                (out / "codex-plugin" / "mindthus").resolve(),
            )

    def test_generated_portable_packs_runtime_diagnostic_accepts_namespaced_layouts(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "release"
            built = subprocess.run(
                [sys.executable, str(script), "--package", "skills", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr + built.stdout)

            for pack_root in (out / "codex", out / "opencode"):
                with self.subTest(pack_root=str(pack_root)):
                    diagnostic = subprocess.run(
                        [
                            sys.executable,
                            str(pack_root / "scripts" / "log-mindthus-runtime.py"),
                            "--repo-root",
                            str(pack_root),
                            "--marketplace-root",
                            str(pack_root),
                            "--cache-root",
                            str(pack_root),
                            "--json",
                            "--strict",
                        ],
                        text=True,
                        capture_output=True,
                    )
                    self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr + diagnostic.stdout)
                    payload = json.loads(diagnostic.stdout)
                    self.assertEqual(payload["summary"]["status"], "ok")
                    resolved = payload["locations"]["repo"]["files"][
                        "skills/_runtime/judgment/trace.py"
                    ]["resolved_relative_path"]
                    self.assertIn("mindthus/_runtime/judgment/trace.py", resolved)

    def test_generated_plugin_carries_judgment_trace_and_case_export_tools(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "release"
            built = subprocess.run(
                [sys.executable, str(script), "--package", "plugins", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr + built.stdout)
            plugin = out / "codex-plugin" / "mindthus"
            for rel in (
                "scripts/runtime_import.py",
                "scripts/validate-judgment-trace.py",
                "scripts/export-mindthus-case.py",
                "scripts/validate-mindthus-case.py",
                "_runtime/judgment/resources/judgment-trace.schema.json",
                "_runtime/judgment/resources/judgment-trace-v1.schema.json",
                "_runtime/judgment/resources/judgment-trace-v1.1.schema.json",
                "_runtime/judgment/resources/case-export-manifest.schema.json",
            ):
                self.assertTrue((plugin / rel).is_file(), rel)

            trace = plugin / "_runtime" / "judgment" / "fixtures" / "traces" / "intervention.json"
            summary = (
                plugin
                / "_runtime"
                / "judgment"
                / "fixtures"
                / "case-summaries"
                / "value-delta.json"
            )
            trace_check = subprocess.run(
                [sys.executable, str(plugin / "scripts" / "validate-judgment-trace.py"), str(trace)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(trace_check.returncode, 0, trace_check.stderr + trace_check.stdout)

            export_root = root / "exports"
            exported = subprocess.run(
                [
                    sys.executable,
                    str(plugin / "scripts" / "export-mindthus-case.py"),
                    "--trace",
                    str(trace),
                    "--summary",
                    str(summary),
                    "--case-type",
                    "value_delta",
                    "--case-id",
                    "packaged-case-export",
                    "--out-dir",
                    str(export_root),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(exported.returncode, 0, exported.stderr + exported.stdout)
            package = export_root / "mindthus-case-packaged-case-export"
            package_check = subprocess.run(
                [sys.executable, str(plugin / "scripts" / "validate-mindthus-case.py"), str(package)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(package_check.returncode, 0, package_check.stderr + package_check.stdout)
            self.assertIn("review_required_before_share: true", package_check.stdout)

    def test_release_pack_runs_case_prep_across_supported_layouts(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "release"
            built = subprocess.run(
                [sys.executable, str(script), "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr + built.stdout)
            layouts = (
                (
                    "codex-plugin",
                    out / "codex-plugin" / "mindthus" / "skills" / "case-prep" / "scripts" / "prepare_case.py",
                    out / "codex-plugin" / "mindthus" / "_runtime",
                ),
                (
                    "claude-plugin",
                    out / "claude-code" / "claude-plugin" / "skills" / "case-prep" / "scripts" / "prepare_case.py",
                    out / "claude-code" / "claude-plugin" / "skills" / "_runtime",
                ),
                (
                    "claude-portable",
                    out / "claude-code" / "skills" / "case-prep" / "scripts" / "prepare_case.py",
                    out / "claude-code" / "skills" / "_runtime",
                ),
                (
                    "codex-portable",
                    out / "codex" / "skills" / "mindthus" / "case-prep" / "scripts" / "prepare_case.py",
                    out / "codex" / "skills" / "mindthus" / "_runtime",
                ),
                (
                    "opencode-portable",
                    out / "opencode" / ".opencode" / "skills" / "mindthus" / "case-prep" / "scripts" / "prepare_case.py",
                    out / "opencode" / ".opencode" / "skills" / "mindthus" / "_runtime",
                ),
            )
            for label, prepare, runtime in layouts:
                with self.subTest(layout=label):
                    self.assertTrue(prepare.is_file(), prepare)
                    trace = runtime / "judgment" / "fixtures" / "traces" / "intervention.json"
                    summary = runtime / "judgment" / "fixtures" / "case-summaries" / "judgment-failure.json"
                    export_root = root / f"exports-{label}"
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(prepare),
                            "judgment",
                            "--trace",
                            str(trace),
                            "--summary",
                            str(summary),
                            "--case-type",
                            "judgment_failure",
                            "--case-id",
                            f"packaged-{label}",
                            "--out-dir",
                            str(export_root),
                            "--json",
                        ],
                        text=True,
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                    payload = json.loads(result.stdout)
                    self.assertTrue(Path(payload["archive_path"]).is_file())
                    self.assertTrue(payload["review_required_before_share"])
                    self.assertFalse(payload["automatic_upload"])

                    collection_result = subprocess.run(
                        [
                            sys.executable,
                            str(prepare),
                            "collection",
                            "--case-dir",
                            payload["package_dir"],
                            "--collection-id",
                            f"packaged-collection-{label}",
                            "--out-dir",
                            str(root / f"collections-{label}"),
                            "--json",
                        ],
                        text=True,
                        capture_output=True,
                    )
                    self.assertEqual(
                        collection_result.returncode,
                        0,
                        collection_result.stderr + collection_result.stdout,
                    )
                    collection_payload = json.loads(collection_result.stdout)
                    self.assertEqual(collection_payload["mode"], "collection")
                    self.assertEqual(collection_payload["item_count"], 1)
                    self.assertTrue(Path(collection_payload["archive_path"]).is_file())

            plugin = out / "codex-plugin" / "mindthus"
            mission = root / "packaged-mission"
            initialized = subprocess.run(
                [
                    sys.executable,
                    str(plugin / "skills" / "tplan" / "scripts" / "init_lite.py"),
                    "--dir",
                    str(mission),
                    "--mission-id",
                    "packaged-case-prep",
                    "--title",
                    "Packaged Case Prep",
                    "--objective",
                    "Verify packaged TPlan case preparation.",
                    "--acceptance-evidence",
                    "A1:Packet validates",
                    "--active-task-id",
                    "T1",
                    "--active-task-title",
                    "Prepare packet",
                    "--active-task-contribution",
                    "Create a bounded packet.",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(initialized.returncode, 0, initialized.stderr + initialized.stdout)
            tplan_result = subprocess.run(
                [
                    sys.executable,
                    str(plugin / "skills" / "case-prep" / "scripts" / "prepare_case.py"),
                    "tplan",
                    "--mission-dir",
                    str(mission),
                    "--case-id",
                    "packaged-tplan-case",
                    "--out-dir",
                    str(root / "tplan-export"),
                    "--json",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(tplan_result.returncode, 0, tplan_result.stderr + tplan_result.stdout)
            tplan_payload = json.loads(tplan_result.stdout)
            packet = Path(tplan_payload["package_dir"])
            self.assertTrue((packet / "manifest.json").is_file())
            self.assertFalse((packet / "mission.json").exists())
            self.assertTrue(Path(tplan_payload["archive_path"]).is_file())

    def test_release_pack_rejects_repository_and_nested_output_paths(self):
        script = REPO / "scripts" / "build-release-pack.py"
        for output in (REPO, REPO / "release-inside-repository"):
            with self.subTest(output=str(output)):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(script),
                        "--package",
                        "plugins",
                        "--out",
                        str(output),
                        "--force",
                    ],
                    text=True,
                    capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(
                    "refusing output directory inside protected source tree",
                    result.stderr + result.stdout,
                )
        self.assertFalse((REPO / "release-inside-repository").exists())

    @unittest.skipUnless(importlib.util.find_spec("PIL") is not None, "Pillow is required")
    def test_generated_plugin_runs_documented_atlas_label_and_selection_stages(self):
        from PIL import Image

        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "release"
            built = subprocess.run(
                [sys.executable, str(script), "--package", "plugins", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr)
            plugin = out / "codex-plugin" / "mindthus"
            artifacts = root / "artifacts"
            artifacts.mkdir()
            Image.new("RGB", (90, 90), (90, 110, 130)).save(artifacts / "r01-raw.png")
            (artifacts / "r01-lineage.json").write_text(
                json.dumps({f"R01-E{i:02d}": "R00-E04" for i in range(1, 10)}),
                encoding="utf-8",
            )
            labeler = plugin / "skills" / "tvg" / "scripts" / "atlas" / "label_atlas.py"
            labeled = subprocess.run(
                [
                    sys.executable,
                    str(labeler),
                    "--input",
                    "artifacts/r01-raw.png",
                    "--output",
                    "artifacts/r01-labeled.png",
                    "--layout",
                    "3x3",
                    "--id-prefix",
                    "R01-E",
                    "--lineage-json",
                    "artifacts/r01-lineage.json",
                    "--json-output",
                    "artifacts/r01-labels.json",
                ],
                cwd=root,
                text=True,
                capture_output=True,
            )
            self.assertEqual(labeled.returncode, 0, labeled.stderr + labeled.stdout)
            selector = plugin / "skills" / "tvg" / "scripts" / "atlas" / "build_selection_board.py"
            selected = subprocess.run(
                [
                    sys.executable,
                    str(selector),
                    "--input",
                    "artifacts/r01-raw.png",
                    "--labels-json",
                    "artifacts/r01-labels.json",
                    "--selected",
                    "R01-E01",
                    "R01-E04",
                    "R01-E07",
                    "--output",
                    "artifacts/r01-selected.png",
                    "--json",
                ],
                cwd=root,
                text=True,
                capture_output=True,
            )
            self.assertEqual(selected.returncode, 0, selected.stderr + selected.stdout)
            self.assertTrue((artifacts / "r01-selected.png").is_file())
            packaged_example = (
                plugin
                / "skills"
                / "tvg"
                / "resources"
                / "value-profiles"
                / "cinematic-visual-direction"
                / "examples"
                / "atlas-search-trace.example.json"
            )
            trace_check = subprocess.run(
                [
                    sys.executable,
                    str(plugin / "skills" / "tvg" / "scripts" / "atlas" / "validate_trace.py"),
                    str(packaged_example),
                    "--check-files",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(trace_check.returncode, 0, trace_check.stderr + trace_check.stdout)

    def test_built_helpers_self_locate_runtime_without_pythonpath(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out = tmp_dir / "release"
            built = subprocess.run(
                ["python3", str(script), "--package", "all", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr)

            skill_roots = (
                out / "codex-plugin" / "mindthus" / "skills",
                out / "codex" / "skills" / "mindthus",
                out / "claude-code" / "skills",
                out / "claude-code" / "claude-plugin" / "skills",
                out / "opencode" / ".opencode" / "skills" / "mindthus",
            )
            helper_paths = (
                Path("tplan/scripts/check_mission.py"),
                Path("3l5s/scripts/validate_3l5s_output.py"),
                Path("sela/scripts/validate_sela_output.py"),
                Path("mpg/scripts/validate_mpg_output.py"),
                Path("sra/scripts/validate_sra_output.py"),
                Path("sra/scripts/prepare_sra_run.py"),
                Path("sra/scripts/record_sra_judgment.py"),
                Path("sra/scripts/check_sra_run.py"),
                Path("sra/scripts/render_sra_decision.py"),
                Path("edsp/scripts/validate_edsp_output.py"),
                Path("wae/scripts/validate_wae_output.py"),
                Path("tvg/scripts/validate_tvg_output.py"),
                Path("using-mindthus/scripts/validate_using_mindthus_output.py"),
            )
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            env["PYTHONNOUSERSITE"] = "1"
            for skill_root in skill_roots:
                with self.subTest(layout=str(skill_root)):
                    self.assertTrue((skill_root / "runtime_bootstrap.py").is_file())
                    for helper_path in helper_paths:
                        helper = skill_root / helper_path
                        result = subprocess.run(
                            ["python3", str(helper), "--help"],
                            cwd=tmp_dir,
                            env=env,
                            text=True,
                            capture_output=True,
                        )
                        self.assertEqual(
                            result.returncode,
                            0,
                            f"{helper}:\n{result.stderr}\n{result.stdout}",
                        )

            plugin_root = out / "codex-plugin" / "mindthus"
            self.assertFalse((plugin_root / "skills" / "_runtime").exists())
            self.assertTrue((plugin_root / "_runtime" / "__init__.py").is_file())
            installed_mission = tmp_dir / "installed-smoke"
            initialized = subprocess.run(
                [
                    "python3",
                    str(plugin_root / "skills" / "tplan" / "scripts" / "init_lite.py"),
                    "--dir",
                    str(installed_mission),
                    "--mission-id",
                    "installed-smoke",
                    "--title",
                    "Installed smoke",
                    "--objective",
                    "Prove direct installed helper execution.",
                    "--acceptance-evidence",
                    "A1:Mission validates.",
                    "--active-task-id",
                    "T1",
                    "--active-task-title",
                    "Validate installed runtime",
                    "--active-task-contribution",
                    "Proves runtime self-location.",
                ],
                cwd=tmp_dir,
                env=env,
                text=True,
                capture_output=True,
            )
            self.assertEqual(initialized.returncode, 0, initialized.stderr)
            checked = subprocess.run(
                [
                    "python3",
                    str(plugin_root / "skills" / "tplan" / "scripts" / "check_mission.py"),
                    str(installed_mission),
                ],
                cwd=tmp_dir,
                env=env,
                text=True,
                capture_output=True,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr + checked.stdout)
            explicit_env = {**env, "PYTHONPATH": str(plugin_root)}
            explicit = subprocess.run(
                ["python3", str(plugin_root / "skills" / helper_paths[0]), "--help"],
                cwd=tmp_dir,
                env=explicit_env,
                text=True,
                capture_output=True,
            )
            self.assertEqual(explicit.returncode, 0, explicit.stderr)
            foreign = tmp_dir / "foreign"
            (foreign / "_runtime").mkdir(parents=True)
            (foreign / "_runtime" / "__init__.py").write_text("# wrong runtime\n", encoding="utf-8")
            shadowed_env = {
                **env,
                "PYTHONPATH": f"{foreign}{os.pathsep}{plugin_root.resolve()}",
            }
            shadowed = subprocess.run(
                ["python3", str(plugin_root / "skills" / helper_paths[0]), "--help"],
                cwd=tmp_dir,
                env=shadowed_env,
                text=True,
                capture_output=True,
            )
            self.assertEqual(shadowed.returncode, 0, shadowed.stderr)

    def assert_skill_frontmatter_is_parseable(self, path: Path) -> None:
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), f"{path} missing frontmatter")
        end = text.find("\n---", 4)
        self.assertGreater(end, 0, f"{path} missing frontmatter terminator")
        frontmatter = text[4:end]
        try:
            parsed = parse_frontmatter_mapping(frontmatter)
        except ValueError as exc:
            self.fail(f"{path} has invalid frontmatter: {exc}")
        self.assertIsInstance(parsed, dict, f"{path} frontmatter must be a mapping")
        self.assertIn("name", parsed, f"{path} frontmatter missing name")
        self.assertIn("description", parsed, f"{path} frontmatter missing description")

    def assert_packaged_using_mindthus_primitives(self, skill_dir: Path) -> None:
        fidelity_contract = skill_dir / "resources" / "fidelity-contract.md"
        self.assertTrue(
            fidelity_contract.is_file(),
            f"missing packaged fidelity contract: {fidelity_contract}",
        )
        for filename in USING_MINDTHUS_CONDITIONAL_PRIMITIVES:
            source = (
                REPO / "docs" / "methodologies" / "primitives" / filename
            ).read_text(encoding="utf-8")
            expected = source.replace(
                "../../../skills/using-mindthus/resources/fidelity-contract.md",
                "../fidelity-contract.md",
            )
            packaged = skill_dir / "resources" / "primitives" / filename
            skills_root = next(parent for parent in skill_dir.parents if parent.name == "skills")
            platform_root = skills_root.parent
            if platform_root.name == ".opencode":
                platform_root = platform_root.parent
            shared_path = Path(os.path.relpath(platform_root / "docs/methodologies/shared-primitives.md", packaged.parent)).as_posix()
            expected = expected.replace("../../../skills/using-mindthus/SKILL.md", "../../SKILL.md").replace("../shared-primitives.md", shared_path)
            self.assertTrue(packaged.is_file(), f"missing packaged primitive: {packaged}")
            packaged_text = packaged.read_text(encoding="utf-8")
            self.assertEqual(packaged_text, expected)
            if "../fidelity-contract.md" in packaged_text:
                linked_contract = packaged.parent / "../fidelity-contract.md"
                self.assertTrue(
                    linked_contract.resolve().is_file(),
                    f"broken packaged fidelity link: {packaged} -> {linked_contract}",
                )

    def assert_packaged_sra_context_runtime(self, skill_dir: Path) -> None:
        required = (
            "resources/context-isolation.md",
            "templates/context-input.json",
            "templates/coverage-judgment.json",
            "templates/challenge-judgment.json",
            "templates/situated-judgment.json",
            "templates/reconciliation-judgment.json",
            "scripts/sra_runtime.py",
            "scripts/prepare_sra_run.py",
            "scripts/record_sra_judgment.py",
            "scripts/check_sra_run.py",
            "scripts/render_sra_decision.py",
        )
        for relative in required:
            path = skill_dir / relative
            self.assertTrue(path.is_file(), f"missing packaged SRA runtime surface: {path}")

    def test_readme_names_current_skill_pack_and_tplan(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for phrase in (
            "mindthus:tplan",
            "mindthus:explain",
            "mindthus:*",
            "当前仓库版本：`v1.18.0`",
            "GitHub Releases",
            "局部正确",
            "输入定框审计",
            "framing-risk",
            "AGPLv3 + commercial dual licensing",
            "## 安装",
            "## 验证",
            "## 版本与许可",
        ):
            self.assertIn(phrase, readme)
        self.assertNotIn("维护者需要关注", readme)
        self.assertNotIn("judge JSON", readme)
        self.assertNotIn("not_applicable", readme)
        self.assertNotIn("方法分层纪律", readme)
        self.assertNotIn("Pre-1.0", readme)

    def test_readme_keeps_release_details_out_of_new_user_intro(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        intro = readme.split("## 为什么值得试", 1)[0]

        for phrase in (
            "当前仓库版本",
            "v1.0 Method Fidelity Framework",
            "scripts/log-fidelity-usage.py",
            "版本脉络",
            "GitHub Releases",
            "维护者",
            "judge JSON",
        ):
            self.assertNotIn(phrase, intro)

    def test_readme_links_to_chinese_manual(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for phrase in (
            "SELA / 系统效率碾压局部优势",
            "MPG / 主线-路径博弈 / Mainline-Path Game",
            "3L5S / 三层五步",
            "EDSP / Extreme Deduction + Scenario Projection",
            "WAE / Workflow-Agentic-Evidence",
            "TVG / Thinking Value-Gain",
            "Explain / 解释与表达",
            "TPlan / OKR-Runtime",
            "Anti-Spiral / 反螺旋自检",
        ):
            self.assertIn(phrase, readme)
        self.assertNotIn("实际调用时仍使用", readme)

    def test_public_docs_sync_mpg_unreleased_positioning(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")

        self.assertIn("MPG / 主线-路径博弈", readme)
        self.assertIn("MPG / 主线-路径博弈", agents)
        self.assertIn("## Unreleased", changelog)
        self.assertIn("MPG / 主线-路径博弈", changelog)

    def test_anti_spiral_methodology_resource_exists(self):
        text = (REPO / "docs" / "methodologies" / "anti-spiral-self-audit.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Anti-Spiral Self-Audit", text)
        self.assertIn("methodology resource", text)
        self.assertIn("tplan", text)
        self.assertIn("Third touch, stop first", text)

    def test_changelog_documents_v0_5_release_in_chinese(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## v0.6.3", changelog)
        self.assertIn("发布日期：2026-06-05", changelog)
        self.assertIn("自适应记录密度", changelog)
        self.assertIn("用户可读输出适配", changelog)
        self.assertIn("SubAgents are scouts, not controllers", changelog)
        self.assertIn("## v0.6", changelog)
        self.assertIn("## v0.6.1", changelog)
        self.assertIn("发布日期：2026-05-27", changelog)
        self.assertIn("release pack builder", changelog)
        self.assertIn("source: \"./claude-plugin\"", changelog)
        self.assertIn("Claude Code marketplace", changelog)
        self.assertIn("OpenCode、Claude Code、Codex", changelog)
        self.assertIn("docs/internal/", changelog)
        self.assertIn("--force", changelog)
        self.assertIn("完整包 validator", changelog)
        self.assertIn("发布日期：2026-05-26", changelog)
        self.assertIn("v0.6 和 v0.5.x 的区别", changelog)
        self.assertIn("认知原语", changelog)
        self.assertIn("还没有完整到能成为方法论或哲学框架", changelog)
        self.assertIn("决定判断质量", changelog)
        self.assertIn("微型控制点", changelog)
        self.assertIn("之所以叫“原语”", changelog)
        self.assertIn("之所以叫“认知”", changelog)
        self.assertIn("如何理解、判断、取舍和表达", changelog)
        self.assertIn("不是代码实现细节", changelog)
        self.assertIn("能力跃迁", changelog)
        self.assertIn("AI 认知体系的底层分析/决策底盘", changelog)
        self.assertIn("底盘能力", changelog)
        self.assertIn("`60-70`", changelog)
        self.assertIn("`90+`", changelog)
        self.assertIn("最小充分镜头", changelog)
        self.assertIn("证据与结论上限", changelog)
        self.assertIn("视角与激励施压", changelog)
        self.assertIn("反螺旋刹车", changelog)
        self.assertIn("不堆抽象术语墙", changelog)
        self.assertIn("判断内核入口层", changelog)
        self.assertIn("介入边界", changelog)
        self.assertIn("判断对象路由", changelog)
        self.assertIn("上下文注入口", changelog)
        self.assertIn("方法仲裁", changelog)
        self.assertIn("执行影响要求", changelog)
        self.assertIn("单模型版本", changelog)
        self.assertIn("不声明跨模型鲁棒性", changelog)
        self.assertIn("## v0.5.2", changelog)
        self.assertIn("发布日期：2026-05-23", changelog)
        self.assertIn("No Abstract Jargon Wall", changelog)
        self.assertIn("单 Agent 多角色压力检查", changelog)
        self.assertIn("单 Agent 多角色挑战", changelog)
        self.assertIn("压线摇摆场景", changelog)
        self.assertIn("## v0.5 + v0.5.1", changelog)
        self.assertIn("GitHub Release 以 `v0.5.1` 发布", changelog)
        self.assertIn("没有单独发布 GitHub Release `v0.5`", changelog)
        self.assertIn("发布日期：2026-05-18", changelog)
        self.assertIn("方法分层纪律", changelog)
        self.assertIn("主思想", changelog)
        self.assertIn("从属补漏", changelog)
        self.assertIn("SELA", changelog)
        self.assertIn("时机检查", changelog)
        self.assertIn("EDSP frontmatter 修复", changelog)
        self.assertIn("python3 -m unittest discover -s tests -v", changelog)

    def test_changelog_release_sections_are_chinese_and_not_duplicated(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        lines = changelog.splitlines()
        self.assertEqual(lines.count("## v1.1.2"), 1)
        self.assertEqual(lines.count("## v1.1.1"), 1)
        self.assertEqual(lines.count("## v1.1.0"), 1)
        self.assertEqual(lines.count("## v1.0.1"), 1)
        self.assertEqual(lines.count("## v1.0"), 1)
        self.assertEqual(lines.count("## v0.6.3"), 1)
        self.assertEqual(lines.count("## v0.6.2"), 1)
        self.assertEqual(lines.count("## v0.6.1"), 1)
        self.assertEqual(lines.count("## v0.6"), 1)
        self.assertEqual(lines.count("## v0.5.2"), 1)
        self.assertEqual(lines.count("## v0.5 + v0.5.1"), 1)
        self.assertEqual(lines.count("## v0.5.1"), 0)
        self.assertEqual(lines.count("## v0.5"), 0)
        self.assertEqual(lines.count("## v0.4"), 1)
        self.assertIn("发布日期：2026-05-09", changelog)
        self.assertNotIn("Release date:", changelog)

    def test_sela_methodology_names_the_overall_local_tradeoff(self):
        text = (REPO / "skills" / "sela" / "resources" / "methodology.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("整体与局部", text)
        self.assertIn("可逆", text)
        self.assertIn("反馈", text)
        self.assertIn("可修正", text)
        self.assertIn("不是一次性静态最优", text)

    def test_methodology_pages_exist_and_cover_their_core_claims(self):
        cases = [
            ("sela.md", "系统效率碾压局部优势"),
            ("mpg.md", "Mainline-Path Game"),
            ("3l5s.md", "三层五步"),
            ("edsp.md", "Extreme Deduction + Scenario Projection"),
            ("wae.md", "Workflow-Agentic-Evidence"),
            ("tvg.md", "Thinking Value-Gain"),
            ("tplan.md", "OKR-Runtime"),
            ("anti-spiral-self-audit.md", "反螺旋自检"),
            ("shared-primitives.md", "Cognitive Primitives"),
        ]
        for name, phrase in cases:
            text = (REPO / "docs" / "methodologies" / name).read_text(encoding="utf-8")
            self.assertIn(phrase, text, name)
            self.assertIn("## 这是什么", text, name)
            self.assertIn("## 解决什么问题", text, name)
            self.assertIn("## 核心判断", text, name)
            self.assertIn("## 怎么用", text, name)
            self.assertIn("## 具体案例", text, name)
            self.assertGreaterEqual(text.count("### 案例"), 2, name)
            self.assertIn("## 常见误用", text, name)
            self.assertIn("## 边界", text, name)
            self.assertIn("## 与其他方法的关系", text, name)
            self.assertIn("## 导航", text, name)

    def test_shared_primitives_is_an_index_not_an_extra_method_layer(self):
        text = (REPO / "docs" / "methodologies" / "shared-primitives.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "Cognitive Primitives / 认知原语",
            "方法论之外的小而关键的判断碎片",
            "通过横切方式介入不同方法",
            "This is not a new method layer",
            "Cognitive Primitive Index / 认知原语索引",
            "Use cognitive primitives by reference",
            "Primary owner",
            "Do not copy the full definition",
            "Minimal Sufficient Lens",
            "Evidence / Claim Ceiling",
            "Perspective Pressure",
            "Anti-Spiral",
            "No Abstract Jargon Wall",
        ):
            self.assertIn(phrase, text)

    def test_internal_skill_design_patterns_are_not_user_facing(self):
        text = (REPO / "docs" / "internal" / "skill-design-patterns.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "Internal maintainer note",
            "not part of the shallow user-facing guide",
            "learn that induction method",
            "Judgment Kernel Skill",
            "Cognitive Control Skill",
            "Runtime Governance Skill",
            "Name the cognitive role before naming the implementation shape",
            "Mindthus pattern",
            "General implementation shapes",
        ):
            self.assertIn(phrase, text)

        readme = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("skill-design-patterns.md", readme)
        self.assertNotIn("Judgment Kernel Skill", readme)

    def test_worktree_lifecycle_doc_classifies_cleanup_safely(self):
        text = (REPO / "docs" / "internal" / "worktree-lifecycle.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "Worktree Lifecycle",
            "Audit date: `2026-06-28`",
            "git worktree list --porcelain",
            "Do not remove a dirty or detached worktree blind.",
            "### Keep",
            "### Archive Or Review Before Removal",
            "### Removed In This Cleanup",
            "### Remove Candidates",
            "external detached Codex worktree",
            "archive refs only",
            "The only remaining non-main worktree is the external detached Codex",
            "codex/issue-27-thin-core-tplan-adapter",
            "codex/v0.9-method-fidelity-harness",
            "release/v0.6.2-prep",
        ):
            self.assertIn(phrase, text)

    def test_v0_6_version_acceptance_records_single_model_scope(self):
        text = (
            REPO / "tests" / "mindthus_v0_6_version_acceptance_2026-05-26.md"
        ).read_text(encoding="utf-8")
        for phrase in (
            "Mindthus v0.6 Version Acceptance",
            "single-model release-grade acceptance",
            "Cross-model testing is explicitly deferred",
            "Behavior score: `98 / 100`",
            "Conservative effective score: `92 / 100`",
            "v0.6 is accepted",
            "should not say",
            "proven across models",
        ):
            self.assertIn(phrase, text)

    def test_tplan_methodology_shows_execution_driven_adaptive_planning(self):
        text = (REPO / "docs" / "methodologies" / "tplan.md").read_text(encoding="utf-8")
        for phrase in (
            "OKR-Runtime",
            "动态工作流",
            "每次 checkpoint、evidence、blocker 或 decision hook 都能触发任务树调整",
            "把稳定 Mission 转成任务状态、验收证据、决策钩子和可恢复执行",
            "作为对外主口径",
            "`tplan` 的名字不变",
            "不是为了兼容旧用户",
            "状态恢复、证据约束和决策权限语义",
            "作为 schema migration",
            "`Mission` 对齐 `Objective`",
            "`acceptance criteria / acceptance evidence` 对齐 `Key Results`",
            "`Task / SubTask / Step` 对齐 `initiatives / actions`",
            "Mission 接近 Objective",
            "acceptance evidence 接近 Key Results",
            "OKR + dynamic workflow runtime",
            "不替代项目管理工具",
            "不追求人类团队 OKR 管理",
            "执行驱动的自适应规划",
            "Mission 固定",
            "任务树可以在证据、阻碍和决策信号约束下持续演化",
            "### 架构流程图",
            "```mermaid",
            "选择 active leaf",
            "执行反馈",
            "split signal",
            "blocker / stop report",
            "decision packet",
            "Anti-Spiral gate",
            "Snapshot / Pulse / Gate",
            "winning_candidate",
            "suppressed_candidates",
            "arbitration_trace",
            "基于 Mission signal 的轻量路由",
            "执行不会随手重写计划",
        ):
            self.assertIn(phrase, text)

    def test_orca_dispatch_release_pack_contains_all_deliverables_without_state(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack"
            subprocess.run([sys.executable, str(script), "--out", str(out), "--force"], check=True, capture_output=True, text=True)
            roots = [out / "claude-code" / "skills", out / "claude-code" / "claude-plugin" / "skills", out / "codex" / "skills" / "mindthus", out / "codex-plugin" / "mindthus" / "skills", out / "opencode" / ".opencode" / "skills" / "mindthus"]
            required = {"SKILL.md", "references/protocol.md", "references/runtime-hooks.md", "references/verification-record.md", "scripts/check_close.py", "scripts/orca_runtime_hook.py", "scripts/pi_extension.ts"}
            found = 0
            for root in roots:
                skill = root / "orca-dispatch"
                if not skill.exists():
                    continue
                found += 1
                actual = {p.relative_to(skill).as_posix() for p in skill.rglob("*") if p.is_file()}
                self.assertTrue(required.issubset(actual), (root, required - actual))
                self.assertNotIn("scripts/bindings.json", actual)
            self.assertGreaterEqual(found, 4)

    def test_skill_frontmatter_has_required_keys(self):
        for path in sorted((REPO / "skills").glob("*/SKILL.md")):
            self.assert_skill_frontmatter_is_parseable(path)

    def test_mindthus_skill_entrypoints_stay_within_size_budget(self):
        budget_bytes = 10 * 1024
        oversized = {
            path.parent.name: path.stat().st_size
            for path in sorted((REPO / "skills").glob("*/SKILL.md"))
            if path.parent.name != "using-mindthus" and path.stat().st_size > budget_bytes
        }
        self.assertEqual(
            oversized,
            {},
            "Mindthus SKILL.md files should stay thin; move long guidance to resources/ or docs/methodologies/",
        )

    def test_using_mindthus_entrypoint_stays_thin_enough_for_attention(self):
        budget_bytes = 9 * 1024
        path = REPO / "skills" / "using-mindthus" / "SKILL.md"
        self.assertLessEqual(
            path.stat().st_size,
            budget_bytes,
            "using-mindthus is the high-frequency routing entrypoint; keep it under 9KiB and move detailed semantics to conditional resources.",
        )

    def test_using_mindthus_entrypoint_stays_within_word_attention_budget(self):
        path = REPO / "skills" / "using-mindthus" / "SKILL.md"
        word_count = len(path.read_text(encoding="utf-8").split())
        self.assertLessEqual(
            word_count,
            900,
            "using-mindthus should stay under 900 words; move detailed semantics to shared primitives, resources, or validators.",
        )

    def test_using_mindthus_uses_progressive_disclosure_for_detail_contracts(self):
        path = REPO / "skills" / "using-mindthus" / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn("## Runtime Support / 按需支撑", text)
        self.assertIn("主路径已经充分时不用展开", text)
        self.assertIn("发布包别名 `resources/primitives/`", text)
        for filename in USING_MINDTHUS_CONDITIONAL_PRIMITIVES:
            self.assertIn(f"docs/methodologies/primitives/{filename}", text)
        self.assertIn("resources/fidelity-contract.md", text)

    def test_using_mindthus_entrypoint_has_no_empty_markdown_headings(self):
        path = REPO / "skills" / "using-mindthus" / "SKILL.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        empty_headings: list[str] = []
        for index, line in enumerate(lines):
            stripped = line.strip()
            if not stripped.startswith("#"):
                continue
            next_content = next(
                (
                    candidate.strip()
                    for candidate in lines[index + 1 :]
                    if candidate.strip()
                ),
                "",
            )
            if next_content.startswith("#"):
                empty_headings.append(stripped)

        self.assertEqual(
            empty_headings,
            [],
            "using-mindthus should not keep empty routing headings; every heading must carry executable guidance.",
        )

    def test_using_mindthus_entrypoint_limits_marker_chain_density(self):
        path = REPO / "skills" / "using-mindthus" / "SKILL.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        long_lines = [
            (line_number, len(line))
            for line_number, line in enumerate(lines, start=1)
            if len(line) > 420
        ]
        semicolon_chains = [
            (line_number, line.count(";"))
            for line_number, line in enumerate(lines, start=1)
            if line.count(";") > 10
        ]

        self.assertEqual([], long_lines, "using-mindthus has overlong marker lines")
        self.assertEqual([], semicolon_chains, "using-mindthus has dense semicolon marker chains")

    def assert_release_pack_excludes_runtime_artifacts(self, out: Path) -> None:
        forbidden_dirs = {
            ".git",
            ".pytest_cache",
            ".tplan",
            ".tvg",
            "__pycache__",
            "artifacts",
            "logs",
            "test",
            "tests",
        }
        forbidden_suffixes = {
            ".gif",
            ".jpeg",
            ".jpg",
            ".log",
            ".mov",
            ".mp4",
            ".png",
            ".pyc",
            ".pyo",
            ".tmp",
            ".webp",
        }
        jsonl_allowlist = {
            Path("claude-code/skills/tplan/templates/evidence.jsonl"),
            Path("claude-code/claude-plugin/skills/tplan/templates/evidence.jsonl"),
            Path("codex/skills/mindthus/tplan/templates/evidence.jsonl"),
            Path("codex-plugin/mindthus/skills/tplan/templates/evidence.jsonl"),
            Path("opencode/.opencode/skills/mindthus/tplan/templates/evidence.jsonl"),
        }
        binary_asset_allowlist: set[Path] = set()
        jsonl_paths: set[Path] = set()
        binary_asset_paths: set[Path] = set()

        for path in out.rglob("*"):
            rel = path.relative_to(out)
            self.assertFalse(
                any(part in forbidden_dirs for part in rel.parts),
                f"release pack should not include runtime/test directory: {rel}",
            )
            if path.is_file():
                if path.suffix in forbidden_suffixes:
                    binary_asset_paths.add(rel)
                lowered = rel.as_posix().lower()
                self.assertNotIn("ab_run", lowered)
                self.assertNotIn("pilot", lowered)
                if path.suffix == ".jsonl":
                    jsonl_paths.add(rel)

        self.assertTrue(
            jsonl_paths.issubset(jsonl_allowlist),
            f"release pack should only include allowlisted jsonl templates: {jsonl_paths - jsonl_allowlist}",
        )
        self.assertTrue(
            binary_asset_paths.issubset(binary_asset_allowlist),
            "release packs should only carry declared Codex plugin visual assets: "
            f"{binary_asset_paths - binary_asset_allowlist}",
        )

    def test_skill_frontmatter_parser_rejects_unquoted_nested_colon(self):
        with self.assertRaises(ValueError):
            parse_frontmatter_mapping(
                "name: tplan\n"
                "description: Use when an AI agent needs an OKR-Runtime: a Mission needs state\n"
            )

    def test_codex_install_doc_names_tplan(self):
        install = (REPO / ".codex" / "INSTALL.md").read_text(encoding="utf-8")
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        script = (REPO / "scripts" / "install-skills.sh").read_text(encoding="utf-8")
        self.assertIn("mindthus:tplan", install)
        self.assertIn("scripts/install-skills.sh", install)
        self.assertNotIn("private `rv198-star/Mindthus` repository", install)
        for text in (install, readme, script):
            self.assertIn("CODEX_HOME", text)
            self.assertIn("skills/mindthus", text)
            self.assertNotIn(".agents/skills/mindthus", text)

    def test_plugin_mode_docs_cover_codex_claude_and_opencode_boundaries(self):
        install = (REPO / ".codex" / "INSTALL.md").read_text(encoding="utf-8")
        readme = (REPO / "README.md").read_text(encoding="utf-8")

        self.assertIn("Codex plugin mode", install)
        self.assertIn("skills-pack mode", install)
        self.assertIn("~/.codex/skills/mindthus", install)
        self.assertIn("using-mindthus", install)
        self.assertIn("清楚低风险任务直接执行", install)

        self.assertIn("plugin mode", readme)
        self.assertIn("### 选择下载包", readme)
        self.assertIn("优先安装插件包", readme)
        self.assertIn("插件不可用或需要 portable skills", readme)
        self.assertIn("Codex App / Codex CLI / Claude Code 支持插件", readme)
        self.assertIn("不使用插件、需要 OpenCode、或只想复制 skills 目录", readme)
        self.assertIn("不要在同一个 client profile 里同时安装 plugin mode 和 skills-pack mode", readme)
        self.assertIn("插件包，供 Codex App / Codex CLI / Claude Code plugin mode 使用", readme)
        self.assertIn("Skills 包，供 Codex skills-pack / Claude Code personal skills / OpenCode 使用", readme)
        self.assertIn("Codex Plugin Mode（推荐）", readme)
        self.assertIn("codex plugin marketplace add /tmp/mindthus-plugins/codex-plugin", readme)
        self.assertIn("codex plugin list --marketplace mindthus --available --json", readme)
        self.assertNotIn("codex plugin list --marketplace mindthus --available\n", readme)
        self.assertIn("codex plugin add mindthus@mindthus", readme)
        self.assertIn("Claude Code Plugin Mode（推荐）", readme)
        self.assertIn("claude plugin marketplace add /tmp/mindthus-plugins/claude-code", readme)
        self.assertIn("claude plugin install mindthus@mindthus", readme)
        self.assertIn("可直接提到 `mindthus:tplan`", readme)
        self.assertIn("调用 `/mindthus:using-mindthus`", readme)
        self.assertIn("Codex Skills-Pack Mode", readme)
        self.assertIn("Claude Code Personal Skills Mode", readme)
        self.assertIn("/mindthus:using-mindthus", readme)
        self.assertIn("Claude Code", readme)
        self.assertIn("OpenCode", readme)
        self.assertIn("在该 OpenCode project 中使用", readme)

    def test_readme_claude_personal_skills_mode_copies_runtime_support(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        section = readme.split("### Claude Code Personal Skills Mode", 1)[1].split(
            "### OpenCode", 1
        )[0]

        self.assertIn("/tmp/mindthus-skills/claude-code/skills/_runtime", section)
        self.assertIn("$HOME/.claude/skills/_runtime", section)
        self.assertIn("runtime_bootstrap.py", section)
        self.assertIn("不是可调用 skill", section)

    def test_claude_personal_skills_copy_layout_keeps_validator_runtime_imports_working(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out = tmp_dir / "release"
            result = subprocess.run(
                ["python3", str(script), "--package", "skills", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            home = tmp_dir / "home"
            skills_home = home / ".claude" / "skills"
            skills_home.mkdir(parents=True)

            packaged_skills = out / "claude-code" / "skills"
            shutil.copytree(packaged_skills / "_runtime", skills_home / "_runtime")
            shutil.copy2(packaged_skills / "runtime_bootstrap.py", skills_home / "runtime_bootstrap.py")
            for skill in packaged_skills.iterdir():
                if not (skill / "SKILL.md").is_file():
                    continue
                shutil.copytree(skill, skills_home / skill.name)

            payload = tmp_dir / "sela-output.json"
            payload.write_text(
                json.dumps(
                    {
                        "schema_version": "sela-fidelity-v0.1",
                        "method": "SELA",
                        "applicability": "transfer",
                        "plain_language_conclusion": "SELA is not dominant here.",
                        "exit_reason": "Another method owns the active hard judgment.",
                        "transfer_to": "WAE",
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

            validator = skills_home / "sela" / "scripts" / "validate_sela_output.py"
            result = subprocess.run(
                ["python3", str(validator), str(payload)],
                text=True,
                capture_output=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("method exit accepted: transfer", result.stdout)

    def test_install_script_exists_and_has_valid_shell_syntax(self):
        script = REPO / "scripts" / "install-skills.sh"
        self.assertTrue(script.exists())
        result = subprocess.run(["bash", "-n", str(script)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_codex_install_script_links_pack_under_codex_home(self):
        script = REPO / "scripts" / "install-skills.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            home = tmp_dir / "home"
            codex_home = tmp_dir / "codex-home"
            home.mkdir()
            env = os.environ.copy()
            env["HOME"] = str(home)
            env["CODEX_HOME"] = str(codex_home)

            result = subprocess.run(
                ["bash", str(script), "codex", "--repo", str(REPO), "--force"],
                text=True,
                capture_output=True,
                env=env,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            target = codex_home / "skills" / "mindthus"
            self.assertTrue(target.is_symlink(), result.stdout)
            self.assertEqual(target.resolve(), REPO / "skills")
            self.assertTrue((target / "tplan" / "SKILL.md").exists())
            self.assertTrue((target / "codex-dispatch" / "SKILL.md").is_file())
            self.assertIn(str(target), result.stdout)

    def test_codex_install_script_defaults_to_home_codex_skills(self):
        script = REPO / "scripts" / "install-skills.sh"
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            env = os.environ.copy()
            env["HOME"] = str(home)
            env.pop("CODEX_HOME", None)

            result = subprocess.run(
                ["bash", str(script), "codex", "--repo", str(REPO), "--force"],
                text=True,
                capture_output=True,
                env=env,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            target = home / ".codex" / "skills" / "mindthus"
            self.assertTrue(target.is_symlink(), result.stdout)
            self.assertEqual(target.resolve(), REPO / "skills")
            self.assertTrue((target / "tplan" / "SKILL.md").exists())

    def test_claude_install_script_skips_runtime_support_and_codex_dispatch(self):
        script = REPO / "scripts" / "install-skills.sh"
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            env = os.environ.copy()
            env["HOME"] = str(home)

            result = subprocess.run(
                ["bash", str(script), "claude", "--repo", str(REPO), "--force"],
                text=True,
                capture_output=True,
                env=env,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((home / ".claude" / "skills" / "_runtime").exists())
            self.assertFalse((home / ".claude" / "skills" / "codex-dispatch").exists())
            self.assertTrue((home / ".claude" / "skills" / "tplan").is_symlink(), result.stdout)
            self.assertTrue((home / ".claude" / "skills" / "sela").is_symlink(), result.stdout)
            self.assertIn("repo-local _runtime", result.stdout)
            self.assertIn("copy _runtime plus runtime_bootstrap.py", result.stdout)

    @staticmethod
    def _static_release_asset_paths(root):
        paths = []
        for platform, skill_prefix in (("claude-code/claude-plugin", "skills"),
                                       ("codex", "skills/mindthus"),
                                       ("opencode", ".opencode/skills/mindthus")):
            base = root / platform
            paths.extend(base / name for name in ("LICENSE", "COMMERCIAL-LICENSE.md", "scripts/run-fidelity-judge.py"))
            paths.append(base / skill_prefix / "sela/rubrics/judge.md")
        for platform in ("claude-code", "claude-code/claude-plugin", "codex", "codex-plugin/mindthus", "opencode"):
            paths.append(root / platform / "docs/methodologies/primitives/whole-elephant-protocol.md")
        return paths

    def _assert_packaged_fidelity_assets(self, root):
        for path in self._static_release_asset_paths(root):
            self.assertTrue(path.is_file(), str(path.relative_to(root)))

    def test_fidelity_asset_coverage_detects_each_missing_packaged_file(self):
        # Retirement evidence: every assertion moved from v1.0 still detects its loss.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self._static_release_asset_paths(root)
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture", encoding="utf-8")
            self._assert_packaged_fidelity_assets(root)
            for path in paths:
                with self.subTest(asset=str(path.relative_to(root))):
                    path.unlink()
                    with self.assertRaises(AssertionError):
                        self._assert_packaged_fidelity_assets(root)
                    path.write_text("fixture", encoding="utf-8")

    def test_release_pack_builder_creates_claude_marketplace_root_layout(self):
        script = REPO / "scripts" / "build-release-pack.py"
        self.assertTrue(script.exists())
        syntax = subprocess.run(
            ["python3", "-m", "py_compile", str(script)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        blocked = subprocess.run(
            ["python3", str(script), "--out", str(REPO), "--force"],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("protected source tree", blocked.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "release"
            result = subprocess.run(
                ["python3", str(script), "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assert_release_pack_excludes_runtime_artifacts(out)
            self._assert_packaged_fidelity_assets(out)

            for skill_dir in (
                out / "claude-code" / "claude-plugin" / "skills" / "using-mindthus",
                out / "claude-code" / "skills" / "using-mindthus",
                out / "codex-plugin" / "mindthus" / "skills" / "using-mindthus",
                out / "codex" / "skills" / "mindthus" / "using-mindthus",
                out
                / "opencode"
                / ".opencode"
                / "skills"
                / "mindthus"
                / "using-mindthus",
            ):
                self.assert_packaged_using_mindthus_primitives(skill_dir)

            for skill_dir in (
                out / "claude-code" / "claude-plugin" / "skills" / "sra",
                out / "claude-code" / "skills" / "sra",
                out / "codex-plugin" / "mindthus" / "skills" / "sra",
                out / "codex" / "skills" / "mindthus" / "sra",
                out / "opencode" / ".opencode" / "skills" / "mindthus" / "sra",
            ):
                self.assert_packaged_sra_context_runtime(skill_dir)

            marketplace_path = out / "claude-code" / ".claude-plugin" / "marketplace.json"
            plugin_path = out / "claude-code" / "claude-plugin" / ".claude-plugin" / "plugin.json"
            self.assertTrue(marketplace_path.exists())
            self.assertTrue(plugin_path.exists())

            marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
            plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
            source = marketplace["plugins"][0]["source"]
            self.assertEqual(source, "./claude-plugin")
            self.assertNotIn("..", source)
            self.assertEqual(plugin["version"], "1.18.0")
            self.assertTrue((out / "claude-code" / "claude-plugin" / "skills" / "tplan" / "SKILL.md").exists())
            self.assertTrue((out / "claude-code" / "claude-plugin" / "skills" / "mpg" / "SKILL.md").exists())
            self.assertTrue((out / "claude-code" / "claude-plugin" / "skills" / "sra" / "SKILL.md").exists())
            claude_hook_config_path = out / "claude-code" / "claude-plugin" / "hooks" / "hooks.json"
            claude_hook_script_path = out / "claude-code" / "claude-plugin" / "hooks" / "session-start"
            self.assertTrue(claude_hook_config_path.exists())
            self.assertTrue(claude_hook_script_path.exists())
            claude_hook_config = json.loads(claude_hook_config_path.read_text(encoding="utf-8"))
            session_start_hooks = claude_hook_config["hooks"]["SessionStart"]
            self.assertEqual(session_start_hooks[0]["matcher"], "startup|clear|compact")
            self.assertEqual(
                session_start_hooks[0]["hooks"][0]["command"],
                '"${CLAUDE_PLUGIN_ROOT}/hooks/session-start"',
            )
            self.assertFalse(session_start_hooks[0]["hooks"][0]["async"])
            claude_hook_script = claude_hook_script_path.read_text(encoding="utf-8")
            self.assertIn("MINDTHUS_ROUTER_CONTEXT", claude_hook_script)
            self.assertIn("mindthus:using-mindthus", claude_hook_script)
            self.assertIn("upstream brainstorming/design workflow", claude_hook_script)
            self.assertIn("Superpowers Brainstorm", claude_hook_script)
            self.assertIn("hard judgment point", claude_hook_script)
            self.assertIn("scarce-resource allocation", claude_hook_script)
            self.assertIn("directly", claude_hook_script)
            self.assertNotIn("v3", claude_hook_script.lower())
            for path in sorted((out / "claude-code" / "claude-plugin" / "skills").glob("*/SKILL.md")):
                self.assert_skill_frontmatter_is_parseable(path)
            self.assertTrue((out / "claude-code" / "skills" / "tplan" / "SKILL.md").exists())
            self.assertTrue((out / "claude-code" / "skills" / "mpg" / "SKILL.md").exists())
            self.assertTrue((out / "claude-code" / "skills" / "sra" / "SKILL.md").exists())
            self.assertTrue((out / "claude-code" / "docs" / "methodologies" / "shared-primitives.md").exists())
            self.assertTrue(
                (out / "claude-code" / "claude-plugin" / "scripts" / "run-fidelity-judge.py").exists()
            )
            self.assertTrue(
                (out / "claude-code" / "claude-plugin" / "scripts" / "log-fidelity-usage.py").exists()
            )
            self.assertTrue(
                (out / "claude-code" / "claude-plugin" / "scripts" / "log-mindthus-runtime.py").exists()
            )
            self.assertTrue(
                (
                    out
                    / "claude-code"
                    / "claude-plugin"
                    / "docs"
                    / "methodologies"
                    / "shared-primitives.md"
                ).exists()
            )
            self.assertFalse((out / "claude-code" / "claude-plugin" / "docs" / "internal").exists())
            self.assertFalse((out / "claude-code" / "claude-plugin" / "docs" / "superpowers").exists())

            self.assertTrue((out / "codex" / "skills" / "mindthus" / "tplan" / "SKILL.md").exists())
            self.assertTrue((out / "codex" / "skills" / "mindthus" / "mpg" / "SKILL.md").exists())
            self.assertTrue((out / "codex" / "skills" / "mindthus" / "sra" / "SKILL.md").exists())
            for path in sorted((out / "codex" / "skills" / "mindthus").glob("*/SKILL.md")):
                self.assert_skill_frontmatter_is_parseable(path)
            self.assertTrue((out / "codex" / "AGENTS.md").exists())
            self.assertTrue((out / "codex" / "docs" / "methodologies" / "shared-primitives.md").exists())
            self.assertFalse((out / "codex" / "docs" / "internal").exists())
            self.assertFalse((out / "codex" / "docs" / "superpowers").exists())
            codex_agents = (out / "codex" / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("`skills/mindthus/sela/`", codex_agents)
            self.assertIn("`skills/mindthus/mpg/`", codex_agents)
            self.assertIn("`skills/mindthus/sra/`", codex_agents)
            self.assertNotIn("`skills/sela/`", codex_agents)
            self.assertNotIn("`skills/sra/`", codex_agents)
            codex_sela_doc = (out / "codex" / "docs" / "methodologies" / "sela.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("../../skills/mindthus/sela/SKILL.md", codex_sela_doc)
            self.assertNotIn("../../skills/sela/SKILL.md", codex_sela_doc)
            codex_sra_doc = (out / "codex" / "docs" / "methodologies" / "sra.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("../../skills/mindthus/sra/SKILL.md", codex_sra_doc)
            self.assertNotIn("../../skills/sra/SKILL.md", codex_sra_doc)
            codex_tvg_skill = (out / "codex" / "skills" / "mindthus" / "tvg" / "SKILL.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("scripts/trace/init.py", codex_tvg_skill)
            self.assertTrue((out / "codex/skills/mindthus/tvg/scripts/trace/init.py").is_file())
            self.assertNotIn("python3 skills/tvg/scripts/trace/init.py", codex_tvg_skill)

            codex_plugin_root = out / "codex-plugin" / "mindthus"
            codex_marketplace_path = out / "codex-plugin" / ".agents" / "plugins" / "marketplace.json"
            codex_plugin_manifest_path = codex_plugin_root / ".codex-plugin" / "plugin.json"
            self.assertTrue(codex_marketplace_path.exists())
            self.assertTrue(codex_plugin_manifest_path.exists())
            codex_marketplace = json.loads(codex_marketplace_path.read_text(encoding="utf-8"))
            codex_plugin_manifest = json.loads(codex_plugin_manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(codex_marketplace["name"], "mindthus")
            self.assertEqual(codex_marketplace["plugins"][0]["name"], "mindthus")
            self.assertEqual(
                codex_marketplace["plugins"][0]["source"],
                {"source": "local", "path": "./mindthus"},
            )
            self.assertEqual(codex_marketplace["plugins"][0]["policy"]["installation"], "AVAILABLE")
            self.assertEqual(codex_plugin_manifest["name"], "mindthus")
            self.assertEqual(codex_plugin_manifest["version"], "1.18.0")
            self.assertEqual(codex_plugin_manifest["skills"], "./skills/")
            self.assertEqual(codex_plugin_manifest["license"], "AGPL-3.0-only")
            self.assertEqual(codex_plugin_manifest["interface"]["brandColor"], "#161614")
            self.assertEqual(
                codex_plugin_manifest["interface"]["composerIcon"],
                "./assets/mindthus-icon.svg",
            )
            self.assertEqual(codex_plugin_manifest["interface"]["logo"], "./assets/mindthus-logo.svg")
            self.assertEqual(
                codex_plugin_manifest["interface"]["logoDark"],
                "./assets/mindthus-logo-dark.svg",
            )
            self.assertIn("Judgment framework", codex_plugin_manifest["description"])
            self.assertIn("SPDX AGPL-3.0-only", codex_plugin_manifest["interface"]["longDescription"])
            self.assertIn(
                "commercial licensing is documented",
                codex_plugin_manifest["interface"]["longDescription"],
            )
            self.assertEqual(
                codex_plugin_manifest["interface"]["defaultPrompt"],
                [
                    "Mindthus: frame/whole/binary/spiral/alloc/no-data->mindthus:using-mindthus;"
                    "method-ref direct;evidence1st;Superpowers first."
                ],
            )
            codex_default_prompt = codex_plugin_manifest["interface"]["defaultPrompt"][0]
            self.assertIn("Superpowers", codex_default_prompt)
            self.assertIn("method-ref direct", codex_default_prompt)
            self.assertIn("frame/whole/binary/spiral/alloc/no-data", codex_default_prompt)
            self.assertLessEqual(len(codex_default_prompt), 123)
            self.assertLessEqual(len(codex_default_prompt.encode("utf-8")), 123)
            self.assertNotIn("v3", codex_default_prompt.lower())
            self.assertTrue((codex_plugin_root / "skills" / "tplan" / "SKILL.md").exists())
            self.assertTrue((codex_plugin_root / "skills" / "mpg" / "SKILL.md").exists())
            self.assertTrue((codex_plugin_root / "skills" / "sra" / "SKILL.md").exists())
            self.assertTrue(
                (
                    codex_plugin_root
                    / "skills"
                    / "using-mindthus"
                    / "resources"
                    / "calibration-pairs.yaml"
                ).exists()
            )
            self.assertFalse((codex_plugin_root / "skills" / "_runtime").exists())
            self.assertTrue((codex_plugin_root / "_runtime" / "fidelity" / "core.py").exists())
            for path in sorted((codex_plugin_root / "skills").glob("*/SKILL.md")):
                self.assert_skill_frontmatter_is_parseable(path)
            self.assertTrue((codex_plugin_root / "docs" / "methodologies" / "shared-primitives.md").exists())
            self.assertTrue((codex_plugin_root / "scripts" / "run-fidelity-judge.py").exists())
            self.assertTrue((codex_plugin_root / "scripts" / "log-mindthus-runtime.py").exists())
            for asset_name in (
                "mindthus-icon.svg",
                "mindthus-logo.svg",
                "mindthus-logo-dark.svg",
            ):
                self.assertTrue((codex_plugin_root / "assets" / asset_name).exists())
            icon_svg = (codex_plugin_root / "assets" / "mindthus-icon.svg").read_text(
                encoding="utf-8"
            )
            dark_logo_svg = (
                codex_plugin_root / "assets" / "mindthus-logo-dark.svg"
            ).read_text(encoding="utf-8")
            self.assertIn('fill="#F6F3EC"', icon_svg)
            self.assertIn('stroke="#161614"', icon_svg)
            self.assertIn('fill="#161614"', dark_logo_svg)
            self.assertIn('stroke="#F6F3EC"', dark_logo_svg)
            self.assertTrue(
                (codex_plugin_root / "scripts" / "primitives" / "whole_elephant_validator.py").exists()
            )
            self.assertFalse((codex_plugin_root / "docs" / "internal").exists())
            self.assertFalse((codex_plugin_root / "docs" / "superpowers").exists())

            self.assertTrue(
                (out / "opencode" / ".opencode" / "skills" / "mindthus" / "tplan" / "SKILL.md").exists()
            )
            self.assertTrue(
                (out / "opencode" / ".opencode" / "skills" / "mindthus" / "mpg" / "SKILL.md").exists()
            )
            self.assertTrue(
                (out / "opencode" / ".opencode" / "skills" / "mindthus" / "sra" / "SKILL.md").exists()
            )
            for path in sorted((out / "opencode" / ".opencode" / "skills" / "mindthus").glob("*/SKILL.md")):
                self.assert_skill_frontmatter_is_parseable(path)
            self.assertTrue((out / "opencode" / "AGENTS.md").exists())
            self.assertTrue((out / "opencode" / "docs" / "methodologies" / "shared-primitives.md").exists())
            self.assertFalse((out / "opencode" / "docs" / "internal").exists())
            self.assertFalse((out / "opencode" / "docs" / "superpowers").exists())
            opencode_agents = (out / "opencode" / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("`.opencode/skills/mindthus/sela/`", opencode_agents)
            self.assertIn("`.opencode/skills/mindthus/mpg/`", opencode_agents)
            self.assertIn("`.opencode/skills/mindthus/sra/`", opencode_agents)
            self.assertNotIn("`skills/sela/`", opencode_agents)
            self.assertNotIn("`skills/sra/`", opencode_agents)
            opencode_sela_doc = (
                out / "opencode" / "docs" / "methodologies" / "sela.md"
            ).read_text(encoding="utf-8")
            self.assertIn("../../.opencode/skills/mindthus/sela/SKILL.md", opencode_sela_doc)
            self.assertNotIn("../../skills/sela/SKILL.md", opencode_sela_doc)
            opencode_sra_doc = (
                out / "opencode" / "docs" / "methodologies" / "sra.md"
            ).read_text(encoding="utf-8")
            self.assertIn("../../.opencode/skills/mindthus/sra/SKILL.md", opencode_sra_doc)
            self.assertNotIn("../../skills/sra/SKILL.md", opencode_sra_doc)
            opencode_tvg_skill = (
                out / "opencode" / ".opencode" / "skills" / "mindthus" / "tvg" / "SKILL.md"
            ).read_text(encoding="utf-8")
            self.assertIn("scripts/trace/init.py", opencode_tvg_skill)
            self.assertTrue((out / "opencode/.opencode/skills/mindthus/tvg/scripts/trace/init.py").is_file())
            self.assertNotIn("python3 skills/tvg/scripts/trace/init.py", opencode_tvg_skill)
            self.assertFalse((out / "opencode-plugin").exists())

            skill_names = ("3l5s", "sra", "sela", "mpg", "edsp", "wae", "tvg", "tplan", "using-mindthus", "case-prep", "explain")
            for platform_dir in (out / "codex", out / "opencode"):
                markdown = "\n".join(
                    path.read_text(encoding="utf-8") for path in sorted(platform_dir.rglob("*.md"))
                )
                for skill_name in skill_names:
                    self.assertNotIn(f"skills/{skill_name}/", markdown)

    def test_release_pack_builder_can_split_plugin_and_skills_packages(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            plugins = tmp_dir / "mindthus-plugins-1.18.0"
            skills = tmp_dir / "mindthus-skills-1.18.0"

            plugin_result = subprocess.run(
                ["python3", str(script), "--package", "plugins", "--out", str(plugins)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(plugin_result.returncode, 0, plugin_result.stderr)
            self.assert_release_pack_excludes_runtime_artifacts(plugins)
            self.assertTrue((plugins / "codex-plugin" / "mindthus" / ".codex-plugin" / "plugin.json").exists())
            self.assertTrue((plugins / "claude-code" / ".claude-plugin" / "marketplace.json").exists())
            self.assert_dispatch_skill_complete(plugins / "codex-plugin" / "mindthus" / "skills")
            self.assertFalse((plugins / "claude-code" / "claude-plugin" / "skills" / "codex-dispatch").exists())
            self.assertFalse((plugins / "codex").exists())
            self.assertFalse((plugins / "opencode").exists())
            self.assertFalse((plugins / "claude-code" / "skills").exists())

            skills_result = subprocess.run(
                ["python3", str(script), "--package", "skills", "--out", str(skills)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(skills_result.returncode, 0, skills_result.stderr)
            self.assert_release_pack_excludes_runtime_artifacts(skills)
            self.assertTrue((skills / "codex" / "skills" / "mindthus" / "tplan" / "SKILL.md").exists())
            self.assertTrue((skills / "claude-code" / "skills" / "tplan" / "SKILL.md").exists())
            self.assert_dispatch_skill_complete(skills / "codex" / "skills" / "mindthus")
            for path in (skills / "claude-code" / "skills", skills / "opencode" / ".opencode" / "skills" / "mindthus"):
                self.assertFalse((path / "codex-dispatch").exists())
            self.assertTrue(
                (skills / "opencode" / ".opencode" / "skills" / "mindthus" / "tplan" / "SKILL.md").exists()
            )
            self.assertTrue(
                (
                    skills
                    / "codex"
                    / "skills"
                    / "mindthus"
                    / "using-mindthus"
                    / "resources"
                    / "calibration-pairs.yaml"
                ).exists()
            )
            self.assertTrue(
                (
                    skills
                    / "claude-code"
                    / "skills"
                    / "using-mindthus"
                    / "resources"
                    / "calibration-pairs.yaml"
                ).exists()
            )
            self.assertTrue(
                (
                    skills
                    / "opencode"
                    / ".opencode"
                    / "skills"
                    / "mindthus"
                    / "using-mindthus"
                    / "resources"
                    / "calibration-pairs.yaml"
                ).exists()
            )
            codex_using_validator = (
                skills
                / "codex"
                / "skills"
                / "mindthus"
                / "using-mindthus"
                / "scripts"
                / "validate_using_mindthus_output.py"
            )
            shadow = tmp_dir / "scripts" / "primitives"
            shadow.mkdir(parents=True)
            (shadow / "__init__.py").write_text("", encoding="utf-8")
            (shadow.parent / "__init__.py").write_text("", encoding="utf-8")
            (shadow / "whole_elephant_validator.py").write_text(
                "raise RuntimeError('shadowed ancestor validator')\n",
                encoding="utf-8",
            )
            near_shadow = skills / "codex" / "skills" / "mindthus" / "scripts" / "primitives"
            near_shadow.mkdir(parents=True)
            (near_shadow / "__init__.py").write_text("", encoding="utf-8")
            (near_shadow.parent / "__init__.py").write_text("", encoding="utf-8")
            (near_shadow / "whole_elephant_validator.py").write_text(
                "raise RuntimeError('near ancestor shadow')\n",
                encoding="utf-8",
            )
            validator_help = subprocess.run(
                ["python3", str(codex_using_validator), "--help"],
                cwd=tmp_dir,
                env={**os.environ, "PYTHONPATH": str(tmp_dir)},
                text=True,
                capture_output=True,
            )
            self.assertEqual(validator_help.returncode, 0, validator_help.stderr)
            self.assertIn("Validate using-mindthus fidelity output shape", validator_help.stdout)
            self.assertFalse((skills / "codex-plugin").exists())
            self.assertFalse((skills / "claude-code" / ".claude-plugin").exists())
            self.assertFalse((skills / "claude-code" / "claude-plugin").exists())

    def assert_dispatch_skill_complete(self, skills_root):
        skill = skills_root / "codex-dispatch"
        self.assert_skill_frontmatter_is_parseable(skill / "SKILL.md")
        for reference in ("host-operations.md", "batch-handoff.md"):
            self.assertTrue((skill / "references" / reference).is_file())
        result = subprocess.run(
            [sys.executable, str(skill / "scripts" / "model_inventory.py"), "--help"],
            cwd=skills_root,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        tplan = skills_root / "tplan"
        self.assertIn("resources/collaboration.md", (tplan / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("platforms/codex.md#ordinary-multi-session-collaboration",
                      (tplan / "resources/collaboration.md").read_text(encoding="utf-8"))
        adapter = (tplan / "resources/platforms/codex.md").read_text(encoding="utf-8")
        self.assertIn("codex-dispatch/SKILL.md", adapter)
        with tempfile.TemporaryDirectory() as work:
            smoke = subprocess.run(
                [sys.executable, str(tplan / "scripts/collaboration_example.py"),
                 "--work-dir", str(Path(work).resolve() / "mission-smoke")],
                cwd=work, text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(smoke.returncode, 0, smoke.stderr + smoke.stdout)
            self.assertEqual(json.loads(smoke.stdout)["task_T1"], "completed")

    def test_hook_install_json_block_parses(self):
        """The hooks.json example in inbox-and-hooks.md must be valid JSON
        that a user can paste directly — and it must carry the Stop entry."""
        doc = (REPO / "skills" / "codex-dispatch" / "references" / "inbox-and-hooks.md").read_text(
            encoding="utf-8"
        )
        marker = "```json"
        start = doc.index(marker) + len(marker)
        end = doc.index("```", start)
        config = json.loads(doc[start:end])
        stop_entries = config["hooks"]["Stop"]
        self.assertTrue(stop_entries)
        commands = [
            hook["command"]
            for entry in stop_entries
            for hook in entry["hooks"]
        ]
        self.assertTrue(
            any("dispatch_stop_hook.py" in command for command in commands),
            commands,
        )

    def test_release_pack_includes_cinematic_profile_adapters_and_atlas_runtime(self):
        script = REPO / "scripts" / "build-release-pack.py"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "release"
            result = subprocess.run(
                ["python3", str(script), "--package", "skills", "--out", str(out)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            profiles = (
                out
                / "codex"
                / "skills"
                / "mindthus"
                / "tvg"
                / "resources"
                / "value-profiles"
            )
            canonical = profiles / "cinematic-visual-direction"
            legacy = profiles / "cinematic-colossal-realism"
            tvg_root = out / "codex" / "skills" / "mindthus" / "tvg"
            self.assertTrue((canonical / "profile.md").exists())
            self.assertTrue((canonical / "resources" / "director-controls.json").exists())
            self.assertTrue(
                (canonical / "resources" / "scene-adapters" / "colossal-pressure.json").exists()
            )
            self.assertTrue((canonical / "scripts" / "lint_prompt_packet.py").exists())
            self.assertTrue((canonical / "examples" / "atlas-search-workflow.md").exists())
            self.assertTrue((legacy / "profile.md").exists())
            self.assertTrue((legacy / "resources" / "subject-taxonomy.json").exists())
            self.assertTrue((legacy / "examples" / "loop-assisted-image-comparison.md").exists())
            self.assertTrue((tvg_root / "resources" / "atlas-search-contract.json").exists())
            self.assertTrue((tvg_root / "scripts" / "atlas" / "label_atlas.py").exists())
            self.assertTrue((tvg_root / "scripts" / "atlas" / "validate_trace.py").exists())
            self.assertTrue((tvg_root / "scripts" / "atlas" / "build_selection_board.py").exists())


if __name__ == "__main__":
    unittest.main()
