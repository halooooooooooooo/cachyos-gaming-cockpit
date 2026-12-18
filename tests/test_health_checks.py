import unittest
from unittest.mock import patch

import health_checks


class PackageIntegrityTests(unittest.TestCase):
    def test_parses_package_file_warnings(self):
        result = health_checks._integrity_warnings(
            "warning: steam: /usr/bin/steam (Size mismatch)\n"
            "warning: steam: /usr/bin/steam (SHA256 checksum mismatch)\n"
            "warning: mangohud: /usr/bin/mangohud (Modification time mismatch)\n"
        )
        self.assertEqual(len(result["steam"]), 2)
        self.assertEqual(len(result["mangohud"]), 1)

    def test_parses_package_summary_missing_files(self):
        result = health_checks._integrity_warnings("steam: 100 total files, 2 missing files\n")
        self.assertEqual(result["steam"], ["2 missing file(s)"])

    def test_gaming_scan_uses_qkk_and_lists_affected_packages(self):
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[
                 (0, "steam\nmangohud\n"),
                 (1, "warning: steam: /usr/bin/steam (SHA256 checksum mismatch)\n"),
                 (0, "mangohud: 12 total files, 0 altered files"),
             ]) as run:
            result = health_checks.scan_integrity(False)
        self.assertEqual(result["packages"], ["steam"])
        self.assertEqual(result["checked"], ["steam", "mangohud"])
        self.assertIn("SHA256 checksum mismatch", result["details"])
        self.assertEqual(run.call_args_list[1].args[0], ["pacman", "-Qkk", "steam"])

    def test_full_scan_uses_qkk_for_all_packages(self):
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[
                 (1, "warning: example: /usr/bin/example (Size mismatch)\n"),
                 (0, "example\n"),
             ]) as run:
            result = health_checks.scan_integrity(True)
        self.assertEqual(run.call_args_list[0].args[0], ["pacman", "-Qkk"])
        self.assertEqual(result["packages"], ["example"])
        self.assertFalse(result["ok"])

    def test_nvidia_flip_trace_is_one_grouped_diagnostic(self):
        output = (
            "2026-12-17T22:27:37-08:00 cachyos kernel: RIP: __nv_drm_handle_flip_event+0x1e4/0x1f0 [nvidia_drm]\n"
            "2026-12-17T22:27:37-08:00 cachyos kernel: nv_drm_event_callback+0x7b/0xb0 [nvidia_drm]\n"
            "2026-12-17T22:27:37-08:00 cachyos kernel: nvKmsKapiHandleEventQueueChange+0x143/0x1e0 [nvidia_modeset]\n"
            "2026-12-17T22:27:37-08:00 cachyos kernel: Tainted: G        W  O\n"
        )
        findings = health_checks.classify_kernel_events(output)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["id"], "nvidia-drm-flip")
        self.assertEqual(findings[0]["occurrences"], 1)
        self.assertFalse(findings[0]["repairable"])
        self.assertIn("does not establish", findings[0]["summary"])

    def test_tainted_marker_does_not_duplicate_specific_nvidia_warning(self):
        output = (
            "2026-12-17T22:27:37-08:00 kernel: __nv_drm_handle_flip_event [nvidia_drm]\n"
            "2026-12-17T22:27:37-08:00 kernel: Tainted: G W O\n"
        )
        findings = health_checks.classify_kernel_events(output)
        self.assertEqual([item["id"] for item in findings], ["nvidia-drm-flip"])

    def test_unreadable_kernel_journal_is_unknown_not_clean(self):
        snapshot = {
            "results": [
                ("Package database", 0, "No database errors have been found!"),
                ("Recent kernel warnings", 1, "Failed to read journal"),
                ("Filesystem capacity", 0, "Filesystem Size Used Avail Use% Mounted on\\n/dev/root 100G 10G 90G 10% /"),
            ],
            "kernel_findings": [],
        }
        result = {"ok": True, "complete": True, "summary": "Clean", "packages": [], "checked": ["steam"]}
        report = health_checks.build_scan_report(result, snapshot)
        self.assertEqual(report["checks"]["kernel"]["status"], "unknown")

    def test_repeated_nvidia_warning_at_two_times_counts_two_events(self):
        output = (
            "2026-12-17T22:27:37-08:00 kernel: __nv_drm_handle_flip_event [nvidia_drm]\n"
            "2026-12-18T01:10:00-08:00 kernel: __nv_drm_handle_flip_event [nvidia_drm]\n"
        )
        findings = health_checks.classify_kernel_events(output)
        self.assertEqual(findings[0]["occurrences"], 2)

    def test_classifies_storage_and_kernel_faults_separately(self):
        output = (
            "2026-12-17T22:27:37-08:00 kernel: BTRFS error (device nvme0n1p6): checksum error\n"
            "2026-12-17T22:27:38-08:00 kernel: nvme nvme0: I/O error\n"
            "2026-12-17T22:27:39-08:00 kernel: BUG: kernel NULL pointer dereference\n"
        )
        findings = health_checks.classify_kernel_events(output)
        self.assertEqual(
            {item["id"] for item in findings},
            {"storage-btrfs", "storage-io", "kernel-crash"},
        )
        self.assertTrue(all(not item["repairable"] for item in findings))

    def test_build_report_separates_repairable_packages_from_nvidia_warning(self):
        kernel = (
            "2026-12-17T22:27:37-08:00 kernel: __nv_drm_handle_flip_event [nvidia_drm]\n"
            "2026-12-17T22:27:37-08:00 kernel: nv_drm_event_callback [nvidia_drm]\n"
        )
        result = {
            "ok": False, "complete": True, "summary": "Gaming stack · 4 packages · 1 warning",
            "packages": ["steam"], "checked": ["steam", "mangohud"],
            "details": "steam: SHA256 checksum mismatch",
        }
        snapshot = {
            "results": [
                ("Package database", 0, "No database errors have been found!"),
                ("Recent kernel warnings", 0, kernel),
                ("Filesystem capacity", 0, "Filesystem Size Used Avail Use% Mounted on\n/dev/nvme0n1p6 1.9T 293G 1.6T 16% /"),
                ("Root filesystem type", 0, "btrfs /dev/nvme0n1p6[/@] rw"),
            ],
            "kernel_findings": health_checks.classify_kernel_events(kernel),
        }
        report = health_checks.build_scan_report(result, snapshot)
        self.assertEqual(report["repairable_packages"], ["steam"])
        self.assertEqual(report["repairable_count"], 1)
        self.assertEqual(report["diagnostic_count"], 1)
        self.assertEqual(report["checks"]["storage"]["status"], "clean")
        ids = {item["id"] for item in report["findings"]}
        self.assertEqual(ids, {"package-files", "nvidia-drm-flip"})

    def test_build_report_marks_nearly_full_root(self):
        snapshot = {
            "results": [
                ("Package database", 0, "No database errors have been found!"),
                ("Recent kernel warnings", 0, ""),
                ("Filesystem capacity", 0, "Filesystem Size Used Avail Use% Mounted on\n/dev/root 100G 96G 4G 96% /"),
            ],
            "kernel_findings": [],
        }
        result = {"ok": True, "complete": True, "summary": "All good", "packages": [], "checked": ["steam"]}
        report = health_checks.build_scan_report(result, snapshot)
        self.assertEqual(report["checks"]["storage"]["status"], "critical")
        self.assertIn("root-storage", {item["id"] for item in report["findings"]})

    def test_repair_command_rejects_shell_injection(self):
        self.assertEqual(
            health_checks.repair_packages_command(["steam", "mangohud"]),
            ["sudo", "pacman", "-S", "mangohud", "steam"],
        )
        with self.assertRaises(ValueError):
            health_checks.repair_packages_command(["steam;rm -rf /"])

    def test_kernel_snapshot_uses_kernel_warning_priority(self):
        with patch.object(health_checks, "run", side_effect=[
            (0, "7.3.9-1-cachyos"),
            (0, "No database errors have been found!"),
            (0, "kernel: __nv_drm_handle_flip_event"),
            (0, "Filesystem Size Used Avail Use% Mounted on\n/dev/root 100G 10G 90G 10% /"),
            (0, "btrfs /dev/root[/@]"),
        ]) as run:
            snapshot = health_checks.system_snapshot()
        kernel_call = next(
            call.args[0] for call in run.call_args_list if "journalctl" in call.args[0][0]
        )
        self.assertIn("warning..alert", kernel_call)
        self.assertIn("-k", kernel_call)
        self.assertIn("kernel_findings", snapshot)


if __name__ == "__main__":
    unittest.main()
