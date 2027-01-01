import json
import re
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]


class ReleaseBoundaryContractTests(unittest.TestCase):
    def test_dual_license_public_boundary_is_declared(self):
        license_text = (REPO / "LICENSE").read_text(encoding="utf-8")
        commercial_text = (REPO / "COMMERCIAL-LICENSE.md").read_text(encoding="utf-8")
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for phrase in (
            "GNU AFFERO GENERAL PUBLIC LICENSE",
            "Version 3, 19 November 2007",
            "TERMS AND CONDITIONS",
            "END OF TERMS AND CONDITIONS",
        ):
            self.assertIn(phrase, license_text)
        for phrase in (
            "AGPLv3",
            "commercial dual licensing",
            "closed-source commercial",
            "private SaaS",
            "commercial integration",
            "separate commercial license",
            "not legal advice",
        ):
            self.assertIn(phrase, commercial_text)
        self.assertIn("https://github.com/rv198-star/Mindthus/issues", commercial_text)
        self.assertIn("prompt-level", commercial_text)
        self.assertIn("AGPLv3 + commercial dual licensing", readme)
        self.assertIn("closed-source commercial use requires a separate commercial license", readme)
        self.assertIn("SPDX `AGPL-3.0-only`", readme)
        self.assertIn("rather than encoded in the SPDX field", readme)

    def test_current_release_log_does_not_record_exact_suite_count(self):
        release_log = (REPO / "docs" / "releases" / "v1.18.1.md").read_text(
            encoding="utf-8"
        )
        self.assertIsNone(re.search(r"\b\d+\s+tests\s+OK\b", release_log))

    def test_collaboration_release_and_guide_embed_both_published_figures(self):
        note = REPO / "docs/releases/v1.15.0.md"
        guide = REPO / "docs/guides/tplan-and-dispatch.md"
        self.assertIn("docs/guides/tplan-and-dispatch.md", (REPO / "README.md").read_text(encoding="utf-8"))
        expected = {REPO / f"docs/assets/collaboration/{stem}.png"
                    for stem in ("tplan-collaboration", "codex-dispatch")}
        for page in (note, guide):
            images = re.findall(r"!\[([^\]]+)\]\(([^)]+)\)", page.read_text(encoding="utf-8"))
            targets = {(page.parent / href).resolve() for _, href in images}
            self.assertEqual(targets, expected)
            for target in targets:
                self.assertEqual(target.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                self.assertTrue(target.with_suffix(".svg").is_file())

    def test_current_release_preserves_stable_and_roi_beta_history(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        builder = (REPO / "scripts" / "build-release-pack.py").read_text(encoding="utf-8")
        runtime_logger = (REPO / "scripts" / "log-mindthus-runtime.py").read_text(encoding="utf-8")
        tplan_manifest = (REPO / "skills" / "tplan" / "resources" / "runtime-manifest.json").read_text(encoding="utf-8")
        release_log = (REPO / "docs" / "releases" / "v1.8.0.md").read_text(encoding="utf-8")
        beta_notes = (REPO / "docs" / "releases" / "v1.8.0-roi-beta.md").read_text(encoding="utf-8")

        self.assertIn("当前仓库版本：`v1.18.1`", readme)
        self.assertEqual(readme.count("当前仓库版本："), 1)
        self.assertIn("Explain / 解释与表达", readme)
        self.assertIn("Visualizations", readme)
        self.assertIn("普通 A/B/C", readme)
        self.assertIn("已固定旧运行时的 Mission 继续使用原版本", readme)
        self.assertIn("docs/releases/v1.18.1.md", readme)
        for package in ("plugins", "skills"):
            self.assertIn(f"releases/download/v1.18.0/mindthus-{package}-1.18.0.tar.gz", readme)
        self.assertIn("mindthus-beta-1.10.1-roi-beta.tar.gz", readme)
        self.assertNotIn("mindthus-beta-1.18.1-roi-beta.tar.gz", readme)
        self.assertIn("Scarce Resource Allocation", readme)
        self.assertIn("## v1.10.1", changelog)
        self.assertIn("## v1.10.0", changelog)
        self.assertIn("补充发布包：1.10.1 ROI Beta", changelog)
        self.assertIn("v1.10.1-roi-beta", changelog)
        self.assertIn("v1.10.0-roi-beta", changelog)
        self.assertIn("## v1.9.1", changelog)
        self.assertIn("## v1.8.0", changelog)
        self.assertIn("补充发布包：1.9.1 ROI Beta", changelog)
        self.assertIn("v1.9.1-roi-beta", changelog)
        self.assertIn('VERSION = "1.18.1"', builder)
        self.assertIn('VERSION = "1.18.1"', runtime_logger)
        # Published history retains its original runtime; the new Stable is explicit.
        self.assertIn("TPlan runtime generation 保持 `1.5.4`",
                      (REPO / "docs/releases/v1.13.0.md").read_text(encoding="utf-8"))
        runtime_manifest = json.loads(tplan_manifest)
        self.assertEqual(runtime_manifest["package_version"], "1.7.0")
        self.assertEqual(runtime_manifest["source_id"], "mindthus-tplan-v1.7.0")
        for capability in ("atomic_command_results", "task_scoped_owner_gate", "tplan.collaboration.v0.1",
                           "tplan.collaboration.native_binding.v0.1"):
            self.assertIn(capability, runtime_manifest["capabilities"])
        for path in ("scripts/query_runtime.py", "scripts/tplan_h1.py", "scripts/collaboration_runtime.py"):
            self.assertIn(path, runtime_manifest["fingerprint_files"])
        for phrase in (
            "# Mindthus v1.8.0 发布说明",
            "发布日期：2026-08-21",
            "根因恢复语义 minor release",
            "Root-Cause Replacement",
            "Affirmative Canonicalization",
            "TPlan runtime generation 保持 `1.5.4`",
            "mindthus-plugins-1.8.0.tar.gz",
            "mindthus-skills-1.8.0.tar.gz",
            "mindthus-beta-1.8.0-roi-beta.tar.gz",
        ):
            self.assertIn(phrase, release_log)
        self.assertIn("`v1.8.0` GitHub Release", beta_notes)
        self.assertIn("Root-Cause Replacement", beta_notes)
        self.assertIn("mindthus-beta-1.8.0-roi-beta.tar.gz", beta_notes)
        self.assertNotIn("Release candidate", release_log + beta_notes)
        self.assertNotIn("Release date:", release_log)

    def test_current_release_explain_versions_are_stable(self):
        skill = (REPO / "skills/explain/SKILL.md").read_text(encoding="utf-8")
        compiler = (REPO / "skills/explain/scripts/explain_compiler/model.py").read_text(encoding="utf-8")
        self.assertIn("version: 1.1.0\n", skill)
        self.assertIn("VERSION = '2.0.0'", compiler)
        self.assertNotIn("-dev.", skill.split("---", 2)[1])

    def test_release_defaults_beta_is_retired_and_current_assets_match(self):
        policy = (REPO / "docs/internal/release-defaults.md").read_text(encoding="utf-8")
        release = (REPO / "docs/releases/v1.18.1.md").read_text(encoding="utf-8")
        historical = (REPO / "docs/releases/v1.10.1.md").read_text(encoding="utf-8")
        prior_beta = (REPO / "docs/releases/v1.10.1-roi-beta.md").read_text(encoding="utf-8")
        self.assertIn("Stable发布不再要求同步ROI Beta", policy)
        self.assertIn("ROI Beta 已停止维护及后续发布", policy)
        self.assertIn("ROI Beta 已停止维护及后续发布", release)
        for name in ("mindthus-plugins-1.18.1.tar.gz", "mindthus-skills-1.18.1.tar.gz"):
            self.assertIn(name, release)
        self.assertNotIn("mindthus-beta-1.18.1-roi-beta.tar.gz", release)
        self.assertIn("覆盖上述两份归档", release)
        self.assertIn("ROI Beta 同步发布", historical)
        self.assertIn("mindthus-beta-1.10.1-roi-beta.tar.gz", historical)
        self.assertIn("SRA-compatible ROI Thin Core", prior_beta)
        self.assertIn("Beta-specific", prior_beta)

    def test_v1_18_1_distinguishes_release_from_native_acceptance(self):
        release = (REPO / "docs/releases/v1.18.1.md").read_text(encoding="utf-8")
        for phrase in (
            "带已知限制收敛发布，不宣称四端验收通过",
            "Orca 1.4.329",
            "ORCA_AGENT_SESSION_ID",
            "thread→Chat",
            "no-deny/no-binding",
            "不是原始 live callback 回执",
            "`check-close` 仍为 `FAIL`",
            "Orca Item 189 未关闭",
        ):
            self.assertIn(phrase, release)

    def test_v1_4_6_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        release_log = (REPO / "docs" / "releases" / "v1.4.6.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("## v1.4.6", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.4.6.md)", changelog)
        for phrase in (
            "# Mindthus v1.4.6 发布日志",
            "发布日期：2026-07-14",
            "TVG-Profile",
            "cinematic-colossal-realism",
            "四层高级包",
            "## Codex 插件图标主题适配",
            "logoDark",
            "mindthus-icon.svg",
            "1.447 < 1.5",
            "v1.4.4-diag",
            "register-hints",
            "semantic triage",
            "SHA256SUMS",
        ):
            self.assertIn(phrase, release_log)

        self.assertNotIn("Release date:", release_log)

    def test_v1_4_3_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        release_log = (REPO / "docs" / "releases" / "v1.4.3.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("## v1.4.3", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.4.3.md)", changelog)
        for phrase in (
            "# Mindthus v1.4.3 发布日志",
            "发布日期：2026-07-06",
            "v1.4.2 GitHub Release 已删除",
            "Compact Semantic Triad / 三根硬支柱",
            "Contrastive Consequence Probe / 后果对比探针",
            "Decision Context Calibration / 决策语境校准",
            "Aspect Ownership Matrix / 切面主导权矩阵",
            "MPG Scalar Commitment Unpack / MPG 标量承诺显影",
            "Method Reference Boundary / 方法引用边界",
            "TVG 外部审查防回归",
            "本版不关闭 #85",
            "本版不新增独立 skill",
            "不声称解决所有 discovery 层误触",
        ):
            self.assertIn(phrase, release_log)

    def test_v1_1_2_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## v1.1.2", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.1.2.md)", changelog)
        self.assertIn("Snapshot / Pulse / Gate", changelog)
        self.assertIn("Mission Pulse", changelog)
        self.assertIn("minimum-pairs", changelog)
        self.assertIn("不声明低频方法 wake-up lift 已被真实 replay 证明", changelog)

        release_log = (REPO / "docs" / "releases" / "v1.1.2.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "# Mindthus v1.1.2 发布日志",
            "发布日期：2026-06-23",
            "Snapshot -> Pulse -> Gate",
            "Scripts observe. Pulse routes. Gates decide.",
            "mission_pulse.py",
            "winning candidate",
            "suppressed candidates",
            "arbitration trace",
            "anti_spiral_audit",
            "minimum-pairs",
            "1.1.2",
            "python3 scripts/build-release-pack.py",
        ):
            self.assertIn(phrase, release_log)

        self.assertNotIn("Release date:", release_log)

    def test_v1_1_1_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## v1.1.1", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.1.1.md)", changelog)
        self.assertIn("TPlan Mission Shared Context Memory", changelog)
        self.assertIn("Router wake-up canary", changelog)
        self.assertIn("preflight_mission.py", changelog)
        self.assertIn("不声明已经证明低频方法唤醒率显著提升", changelog)
        self.assertIn("不继承旧 Mission 的 acceptance authority", changelog)

        release_log = (REPO / "docs" / "releases" / "v1.1.1.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "# Mindthus v1.1.1 发布日志",
            "发布日期：2026-06-17",
            "TPlan Mission Shared Context Memory",
            ".tplan/shared_contexts/tplan_mission_shared_context-<mission_id>.md",
            "preflight_mission.py",
            "source_contexts",
            "Router wake-up canary",
            "baseline-ceiling",
            "不声明已经证明低频方法唤醒率显著提升",
            "不继承旧 Mission 的 acceptance authority",
            "python3 -m unittest discover -s tests -v",
            "python3 scripts/build-release-pack.py",
        ):
            self.assertIn(phrase, release_log)

        self.assertNotIn("Release date:", release_log)

    def test_v1_1_0_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")

        release_log = (REPO / "docs" / "releases" / "v1.1.0.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## v1.1.0", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.1.0.md)", changelog)
        for phrase in (
            "TVG Value Profile",
            "TVG 示例 profile",
            "TPlan Shared Risk Context",
            "TPlan continuation authorization",
            "Codex 安装路径",
            "不会替 agent 判断 profile 是否审美成功",
            "是否具备稳定视觉泛化能力",
        ):
            self.assertIn(phrase, changelog)
        for phrase in (
            "两个影视提示词 / 分镜方向的示范 profile",
            "邵氏清水湾棚拍时代武侠 / 神怪",
            "胡金铨武侠电影",
            "有明确审美目标的 profile",
            "价值定义、输出形态和扩写策略",
            "不是电影史分类结论",
            "如何编写和使用 TVG profile",
            "输出厚度落在哪些可审查单位上",
            "把剧本文字扩成可审查的多镜头提示词",
        ):
            self.assertIn(phrase, release_log)

    def test_v1_0_1_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        text = (REPO / "docs" / "releases" / "v1.0.1.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("## v1.0.1", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.0.1.md)", changelog)
        self.assertIn("当时的 1.0 系列推荐安装版本", changelog)
        self.assertIn("MPG、授权口径、忠实度评审自动化、退出审查和跨模型小样本", changelog)
        self.assertIn("scripts/log-fidelity-usage.py", changelog)
        self.assertNotIn("当前推荐的 1.0 系列安装版本", changelog)

        for phrase in (
            "当时的 1.0 系列推荐安装版本",
            "提供第一版正式可用的判断框架",
            "v1.0 正式能力",
            "`v1.0.1` 同时包含 `v1.0` 的这些更新",
            "MPG / 主线-路径博弈",
            "授权口径",
            "忠实度评审自动化入口",
            "退出审查",
            "跨模型小样本",
            "v1.0.1 补丁能力",
            "Mindthus v1.0 发布日志",
            "https://github.com/rv198-star/Mindthus/blob/v1.0/docs/releases/v1.0.md",
        ):
            self.assertIn(phrase, text)
        self.assertNotIn("当前推荐的 1.0 系列安装版本", text)
        self.assertNotIn("](v1.0.md)", text)
        self.assertNotIn("v0.9", text)
        self.assertNotIn("v0.x", text)

    def test_v1_0_release_surface_is_preserved(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")

        self.assertIn("## v1.0", changelog)
        self.assertIn("v1.0 Method Fidelity Framework", changelog)
        self.assertIn("约束关键判断动作，不约束判断结论", changelog)
        self.assertIn("v0.9", changelog)
        self.assertIn("[完整发布日志](docs/releases/v1.0.md)", changelog)
        self.assertIn("LICENSE blocker closed", changelog)
        self.assertIn("judge automation blocker closed", changelog)
        self.assertIn("challenge_premise escape blocker closed", changelog)
        self.assertIn("cross-model baseline blocker closed", changelog)

    def test_v1_0_release_log_is_chinese_and_release_ready(self):
        text = (REPO / "docs" / "releases" / "v1.0.md").read_text(encoding="utf-8")

        for phrase in (
            "# Mindthus v1.0 发布日志",
            "发布日期：2026-06-08",
            "版本定位",
            "LICENSE blocker closed",
            "Judge automation blocker closed",
            "challenge_premise escape blocker closed",
            "Cross-model baseline blocker closed",
            "AGPLv3",
            "COMMERCIAL-LICENSE.md",
            "scripts/run-fidelity-judge.py",
            "escape_review",
            "opencode/deepseek-v4-flash-free",
            "不声明所有模型、所有方法的普适鲁棒性",
            "验证结果",
            "python3 -m unittest discover -s tests -v",
            "python3 scripts/build-release-pack.py",
        ):
            self.assertIn(phrase, text)

        self.assertNotIn("Release date:", text)

    def test_v0_6_3_release_log_is_chinese_and_release_ready(self):
        text = (REPO / "docs" / "releases" / "v0.6.3.md").read_text(encoding="utf-8")

        for phrase in (
            "# Mindthus v0.6.3 发布日志",
            "发布日期：2026-06-05",
            "版本定位",
            "这次解决了什么",
            "自适应运行",
            "轻，但不降级",
            "runtime level may reduce recording density",
            "must not weaken key risk triggers",
            "init_lite.py",
            "checkpoint.py",
            "用户可读输出",
            "render_user_update.py",
            "只读 SubAgent 加速",
            "SubAgents are scouts, not controllers",
            "candidate findings",
            "#11",
            "#12",
            "#13",
            "验证结果",
            "不声明跨模型鲁棒性",
            "不声称已经给出干净性能证明",
        ):
            self.assertIn(phrase, text)

        self.assertNotIn("Release date:", text)
        self.assertNotIn("Summary", text)

    def test_v0_6_2_release_log_is_chinese_and_release_ready(self):
        text = (REPO / "docs" / "releases" / "v0.6.2.md").read_text(encoding="utf-8")

        for phrase in (
            "# Mindthus v0.6.2 发布日志",
            "发布日期：2026-05-31",
            "版本定位",
            "这次解决了什么",
            "TVG",
            "厚度闸门",
            "输出档位",
            "`insight_dense`",
            "`balanced`",
            "`coverage_rich`",
            "公开技能包发布边界",
            "#9",
            "#10",
            "验证结果",
            "100/100",
            "不声明跨模型鲁棒性",
            "发布后再关闭 #10",
        ):
            self.assertIn(phrase, text)

        self.assertNotIn("Release date:", text)
        self.assertNotIn("Summary", text)

    def test_public_skills_release_boundary_doc_covers_issue_9_contract(self):
        text = (
            REPO / "docs" / "internal" / "public-skills-release-boundary.md"
        ).read_text(encoding="utf-8")

        for phrase in (
            "Private Repository / Public Skills Release Boundary",
            "allowlist-generated release pack",
            "Included file classes",
            "Excluded file classes",
            "Cleanliness validation",
            "Follow-up work orders",
            "scripts/build-release-pack.py",
            "docs/internal/",
            "docs/superpowers/",
            "GitHub Release assets",
            "LICENSE",
            "OpenCode",
            "Claude Code marketplace",
            "Codex",
            "install from the release pack",
        ):
            self.assertIn(phrase, text)

    def test_release_boundary_doc_keeps_current_checkout_install_flow_intact(self):
        text = (
            REPO / "docs" / "internal" / "public-skills-release-boundary.md"
        ).read_text(encoding="utf-8")

        self.assertIn("scripts/install-skills.sh remains the development checkout installer", text)
        self.assertIn("The release installer must operate on the sanitized package", text)
        self.assertIn("Do not make repository privacy, license change, or destructive cleanup part of v0.6.2", text)


if __name__ == "__main__":
    unittest.main()
