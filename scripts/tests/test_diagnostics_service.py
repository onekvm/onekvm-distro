"""Exercise the installed worker's request, failure and boot export paths."""
import os
from concurrent.futures import ThreadPoolExecutor
import time
import uuid
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile


SOURCE = Path(__file__).resolve().parents[2] / "meta-onekvm-bsp/recipes-onekvm/onekvm-machine/machine/diagnostics-job"


class DiagnosticsServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ("bin", "boot", "runtime", "jobs"):
            (self.root / name).mkdir()
        self.write_script("bin/systemctl", '''#!/bin/sh
printf '%s\\n' "$*" >>"$TEST_ROOT/systemctl.log"
case "$1" in
  show) if [ "$4" = Job ]; then cat "$TEST_ROOT/pending" 2>/dev/null || echo 0; else cat "$TEST_ROOT/active" 2>/dev/null || echo inactive; fi ;;
  start) echo activating >"$TEST_ROOT/active" ;;
  is-active) [ "$3" = onekvm-watchdog.service ] && [ -e "$TEST_ROOT/watchdog-active" ] ;;
esac
''')
        self.write_script("bin/mountpoint", '''#!/bin/sh
[ ! -e "$TEST_ROOT/unmounted" ]
''')
        self.write_script("bin/sync", """#!/bin/sh
: >"$TEST_ROOT/sync-entered"
while [ -e "$TEST_ROOT/pause-sync" ]; do /bin/sleep 0.02; done
""")
        self.write_script("bin/sleep", "#!/bin/sh\nexit 0\n")
        self.write_script("collector", '''#!/bin/sh
printf '%s\\n' "$ONEKVM_DIAGNOSTICS_DIR" >>"$TEST_ROOT/collections"
: >"$TEST_ROOT/collector-entered"
while [ -e "$TEST_ROOT/pause-collector" ]; do /bin/sleep 0.02; done
[ ! -e "$TEST_ROOT/fail" ] || exit 1
printf '%s\\n' "${ONEKVM_DIAGNOSTICS_FIRMWARE:-1}" >"$TEST_ROOT/firmware-mode"
printf 'diagnostic archive' >"$ONEKVM_DIAGNOSTICS_DIR/bundle.zip"
printf 'ONEKVM_DIAGNOSTICS_ARCHIVE=%s/bundle.zip\\n' "$ONEKVM_DIAGNOSTICS_DIR"
''')
        script = SOURCE.read_text().replace(
            "/usr/libexec/onekvm/collect-diagnostics", str(self.root / "collector")
        ).replace(
            "/usr/libexec/onekvm/capture-firmware-diagnostics", str(self.root / "restore")
        ).replace("$job/boot-archive", "$job/BOOT_ARCHIVE_MARKER").replace("/run/onekvm-diagnostics", str(self.root / "runtime")).replace(
            "/var/tmp/onekvm/diagnostics/jobs", str(self.root / "jobs")
        ).replace("/boot-requested", "/BOOT_REQUESTED_MARKER").replace("/boot", str(self.root / "boot")).replace("BOOT_ARCHIVE_MARKER", "boot-archive").replace("BOOT_REQUESTED_MARKER", "boot-requested")
        self.write_script("worker", script)
        self.instances = {}
        self.env = dict(os.environ, TEST_ROOT=str(self.root), PATH=f"{self.root}/bin:{os.environ['PATH']}")

    def tearDown(self):
        self.tmp.cleanup()

    def write_script(self, name, body):
        path = self.root / name
        path.write_text(body)
        path.chmod(0o700)

    def call(self, *args, result="success", invocation="11111111111111111111111111111111"):
        return subprocess.run([str(self.root / "worker"), *args], env=dict(self.env, SERVICE_RESULT=result, INVOCATION_ID=invocation), text=True, capture_output=True, timeout=8)

    def run_job(self, destination="runtime", **kwargs):
        pointer = self.root / "runtime/current"
        if pointer.exists() and (self.job() / "destination").read_text().strip() == destination and (self.job() / "state").read_text().strip() == "queued":
            job_id = self.job().name
        else:
            job_id = str(uuid.uuid4())
        self.instances[destination] = f"{destination}:{job_id}"
        return self.call("run", self.instances[destination], **kwargs)

    def finish_job(self, destination="runtime", **kwargs):
        return self.call("finish", self.instances[destination], **kwargs)

    def wait_for(self, name):
        deadline = time.monotonic() + 5
        while not (self.root / name).exists():
            if time.monotonic() >= deadline:
                self.fail(f"Timed out waiting for {name}")
            time.sleep(0.01)

    def background(self, action, instance):
        return subprocess.Popen([str(self.root / "worker"), action, instance],
            env=dict(self.env, SERVICE_RESULT="success", INVOCATION_ID="11111111111111111111111111111111"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def job(self):
        return self.root / "jobs" / (self.root / "runtime/current").read_text().strip()

    def test_boot_export_is_shared_and_does_not_request_core(self):
        started = self.call("start", "boot")
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertEqual(len(started.stdout.strip()), 36)
        self.assertEqual(self.run_job("boot").returncode, 0)
        self.assertEqual(self.finish_job("boot").returncode, 0)
        self.assertEqual((self.job() / "state").read_text().strip(), "done")
        self.assertEqual((self.root / "boot/onekvm-diagnostics.zip").read_bytes(), b"diagnostic archive")
        self.assertEqual((self.root / "firmware-mode").read_text().strip(), "0")
        log = (self.root / "systemctl.log").read_text()
        self.assertIn(f"start --no-block onekvm-diagnostics@boot:{started.stdout.strip()}.service", log)
        self.assertNotIn("stop onekvm.service", log)
        self.assertNotIn("start --no-block onekvm.service", log)

    def test_runtime_target_succeeds_without_boot_and_keeps_zip_temporary(self):
        (self.root / "unmounted").touch()
        started = self.call("start", "runtime")
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertEqual(self.run_job().returncode, 0)
        self.assertEqual(self.finish_job().returncode, 0)
        self.assertEqual((self.job() / "destination").read_text().strip(), "runtime")
        self.assertEqual((self.job() / "state").read_text().strip(), "done")
        self.assertTrue((self.job() / "bundle.zip").is_file())
        self.assertFalse((self.job() / "boot-archive").exists())
        self.assertEqual(list((self.root / "boot").iterdir()), [])
        self.assertEqual((self.root / "firmware-mode").read_text().strip(), "0")
        log = (self.root / "systemctl.log").read_text()
        self.assertNotIn("stop onekvm.service", log)
        self.assertNotIn("start onekvm.service", log)
        self.assertNotIn("stop onekvm-watchdog.service", log)

    def test_core_failure_temporarily_pauses_and_restores_watchdog(self):
        (self.root / "watchdog-active").touch()
        self.assertEqual(self.call("start", "boot").returncode, 0)
        self.assertEqual(self.run_job("boot").returncode, 0)
        self.assertTrue((self.job() / "watchdog-paused").exists())
        self.assertEqual(self.finish_job("boot", result="timeout").returncode, 0)
        log = (self.root / "systemctl.log").read_text()
        self.assertIn("stop onekvm-watchdog.service", log)
        self.assertIn("start --no-block onekvm-watchdog.service", log)

    def test_second_request_returns_the_active_uuid(self):
        self.assertEqual(self.call("start", "boot").returncode, 0)
        original = self.job()
        duplicate = self.call("start")
        self.assertEqual(duplicate.returncode, 0, duplicate.stderr)
        self.assertEqual(duplicate.stdout.strip(), original.name)
        self.assertEqual(self.job(), original)
        self.assertEqual(len(list((self.root / "jobs").iterdir())), 1)

    def test_direct_service_start_creates_a_boot_export_job(self):
        self.assertEqual(self.run_job("boot").returncode, 0)
        self.assertEqual(self.finish_job("boot").returncode, 0)
        self.assertEqual((self.job() / "destination").read_text().strip(), "boot")
        self.assertEqual((self.job() / "state").read_text().strip(), "done")

    def test_restoration_failure_is_reported(self):
        self.assertEqual(self.call("start").returncode, 0)
        self.assertEqual(self.run_job().returncode, 0)
        (self.job() / "restore").mkdir()
        self.write_script("restore", "#!/bin/sh\nexit 1\n")
        self.assertNotEqual(self.finish_job().returncode, 0)
        self.assertEqual((self.job() / "state").read_text().strip(), "error")

    def test_failed_collection_preserves_the_previous_boot_archive(self):
        archive = self.root / "boot/onekvm-diagnostics.zip"
        archive.write_bytes(b"previous archive")
        self.assertEqual(self.call("start", "boot").returncode, 0)
        (self.root / "fail").touch()
        self.assertNotEqual(self.run_job("boot").returncode, 0)
        self.finish_job("boot", result="exit-code")
        self.assertEqual((self.job() / "state").read_text().strip(), "error")
        self.assertEqual(archive.read_bytes(), b"previous archive")

    def test_unmounted_boot_is_rejected_before_queueing(self):
        (self.root / "unmounted").touch()
        self.assertNotEqual(self.call("start", "boot").returncode, 0)
        self.assertFalse((self.root / "runtime/current").exists())

    def test_timeout_is_not_reported_as_success(self):
        self.assertEqual(self.call("start").returncode, 0)
        self.assertEqual(self.run_job().returncode, 0)
        self.finish_job(result="timeout")
        self.assertEqual((self.job() / "state").read_text().strip(), "error")
        self.assertEqual((self.root / "firmware-mode").read_text().strip(), "0")
        self.assertFalse((self.root / "boot/onekvm-diagnostics.zip").exists())

    def test_direct_runtime_unit_does_not_require_boot(self):
        (self.root / "unmounted").touch()
        self.assertEqual(self.run_job("runtime").returncode, 0)
        self.assertEqual(self.finish_job("runtime").returncode, 0)
        self.assertEqual((self.job() / "destination").read_text().strip(), "runtime")
        self.assertEqual((self.job() / "state").read_text().strip(), "done")
        self.assertFalse((self.root / "boot/onekvm-diagnostics.zip").exists())

    def test_direct_competing_unit_joins_without_replacing_or_finishing_another_job(self):
        self.assertEqual(self.call("start", "runtime").returncode, 0)
        self.assertEqual(self.run_job("runtime").returncode, 0)
        original = self.job()
        self.assertEqual(self.run_job("boot", invocation="2222").returncode, 0)
        self.assertEqual(self.finish_job("boot", invocation="2222", result="exit-code").returncode, 0)
        self.assertEqual(self.job(), original)
        self.assertEqual((original / "state").read_text().strip(), "running")
        self.assertEqual(self.finish_job("runtime").returncode, 0)
        self.assertEqual((original / "state").read_text().strip(), "done")

    def test_joining_invocation_does_not_modify_a_previous_success(self):
        self.assertEqual(self.run_job("boot").returncode, 0)
        self.assertEqual(self.finish_job("boot").returncode, 0)
        previous = self.job()
        (self.root / "active").write_text("activating")
        self.assertEqual(self.run_job("runtime", invocation="2222").returncode, 0)
        current = self.job()
        self.assertEqual(self.run_job("boot", invocation="3333").returncode, 0)
        self.assertEqual(self.finish_job("boot", invocation="3333", result="exit-code").returncode, 0)
        self.assertEqual((previous / "state").read_text().strip(), "done")
        self.assertEqual((current / "state").read_text().strip(), "running")
        self.assertEqual(self.finish_job("runtime", invocation="2222").returncode, 0)

    def test_unknown_systemd_instance_is_rejected(self):
        self.assertNotEqual(self.call("run", "unknown").returncode, 0)
        self.assertFalse((self.root / "runtime/current").exists())

    def test_parallel_requests_share_one_systemd_job(self):
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda target: self.call("start", target), ["runtime", "boot"] * 6))
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({result.stdout.strip() for result in results}, {self.job().name})
        self.assertEqual(len(list((self.root / "jobs").iterdir())), 1)
        starts = [line for line in (self.root / "systemctl.log").read_text().splitlines() if line.startswith("start ")]
        self.assertEqual(len(starts), 1)
        self.assertTrue((self.job() / "boot-requested").exists())

    def test_queued_manager_job_is_reused_before_activation(self):
        self.assertEqual(self.call("start").returncode, 0)
        original = self.job()
        (self.root / "active").write_text("inactive")
        (self.root / "pending").write_text("1234 onekvm-diagnostics.service")
        result = self.call("start")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), original.name)

    def test_stale_queued_job_is_replaced(self):
        self.assertEqual(self.call("start").returncode, 0)
        original = self.job()
        (self.root / "active").write_text("inactive")
        result = self.call("start")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(result.stdout.strip(), original.name)
        self.assertEqual((original / "state").read_text().strip(), "error")

    def test_worker_uses_uuid_parameter_without_current_pointer(self):
        started = self.call("start")
        original = self.job()
        (self.root / "runtime/current").unlink()
        instance = f"runtime:{started.stdout.strip()}"
        self.assertEqual(self.call("run", instance).returncode, 0)
        self.assertEqual(self.call("finish", instance).returncode, 0)
        self.assertEqual(self.job(), original)
        self.assertEqual((original / "state").read_text().strip(), "done")

    def test_requests_join_during_collection_and_append_boot_export(self):
        started = self.call("start")
        instance = f"runtime:{started.stdout.strip()}"
        (self.root / "pause-collector").touch()
        worker = self.background("run", instance)
        try:
            self.wait_for("collector-entered")
            for target in ("runtime", "boot"):
                joined = self.call("start", target)
                self.assertEqual(joined.returncode, 0, joined.stderr)
                self.assertEqual(joined.stdout, started.stdout)
            self.assertEqual((self.job() / "state").read_text().strip(), "running")
        finally:
            (self.root / "pause-collector").unlink(missing_ok=True)
            worker.communicate(timeout=5)
        self.assertEqual(worker.returncode, 0)
        self.assertEqual(self.call("finish", instance).returncode, 0)
        self.assertEqual((self.root / "boot/onekvm-diagnostics.zip").read_bytes(), b"diagnostic archive")
        self.assertEqual(len((self.root / "collections").read_text().splitlines()), 1)
        self.assertEqual(len(list((self.root / "jobs").iterdir())), 1)

    def test_request_joins_during_service_restoration(self):
        started = self.call("start")
        self.assertEqual(self.run_job().returncode, 0)
        (self.job() / "restore").mkdir()
        (self.root / "pause-restore").touch()
        self.write_script("restore", """#!/bin/sh
: >"$TEST_ROOT/restore-entered"
while [ -e "$TEST_ROOT/pause-restore" ]; do /bin/sleep 0.02; done
""")
        finishing = self.background("finish", self.instances["runtime"])
        try:
            self.wait_for("restore-entered")
            joined = self.call("start", "boot")
            self.assertEqual(joined.returncode, 0, joined.stderr)
            self.assertEqual(joined.stdout, started.stdout)
        finally:
            (self.root / "pause-restore").unlink(missing_ok=True)
            finishing.communicate(timeout=5)
        self.assertEqual(finishing.returncode, 0)
        self.assertEqual((self.job() / "state").read_text().strip(), "done")
        self.assertTrue((self.job() / "boot-archive").exists())

    def test_request_joins_during_boot_sync(self):
        started = self.call("start", "boot")
        self.assertEqual(self.run_job("boot").returncode, 0)
        (self.root / "pause-sync").touch()
        finishing = self.background("finish", self.instances["boot"])
        try:
            self.wait_for("sync-entered")
            joined = self.call("start")
            self.assertEqual(joined.returncode, 0, joined.stderr)
            self.assertEqual(joined.stdout, started.stdout)
            self.assertEqual((self.job() / "state").read_text().strip(), "running")
        finally:
            (self.root / "pause-sync").unlink(missing_ok=True)
            finishing.communicate(timeout=5)
        self.assertEqual(finishing.returncode, 0)
        self.assertEqual((self.job() / "state").read_text().strip(), "done")

    def test_boot_join_without_mount_does_not_fail_runtime_job(self):
        self.assertEqual(self.call("start").returncode, 0)
        original = self.job()
        (self.root / "unmounted").touch()
        self.assertNotEqual(self.call("start", "boot").returncode, 0)
        self.assertFalse((original / "boot-requested").exists())
        self.assertEqual(self.run_job().returncode, 0)
        self.assertEqual(self.finish_job().returncode, 0)
        self.assertEqual((original / "state").read_text().strip(), "done")

    def test_terminal_uuid_cannot_be_reused_for_collection(self):
        self.assertEqual(self.run_job("boot").returncode, 0)
        self.assertEqual(self.finish_job("boot").returncode, 0)
        original = self.job()
        self.assertNotEqual(self.call("run", self.instances["boot"], invocation="other").returncode, 0)
        self.assertEqual(self.call("finish", self.instances["boot"], invocation="other").returncode, 0)
        self.assertEqual((original / "state").read_text().strip(), "done")
        self.assertEqual(len((self.root / "collections").read_text().splitlines()), 1)

    def test_invalid_uuid_cannot_create_job_directories(self):
        for value in ("", "../etc/passwd", "-" * 36, "x" * 36):
            self.assertNotEqual(self.call("run", f"boot:{value}").returncode, 0)
        self.assertEqual(list((self.root / "jobs").iterdir()), [])


class OnlineCollectorTests(unittest.TestCase):
    def test_real_collector_never_invokes_flash_reader_or_stops_services(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bin").mkdir()
            def script(name, body):
                path = root / "bin" / name
                path.write_text("#!/bin/sh\n" + body)
                path.chmod(0o700)
                return path
            script("systemctl", 'printf "%s\\n" "$*" >>"$TEST_ROOT/services"\n')
            reader = script("capture-firmware-diagnostics", ': >"$TEST_ROOT/flash-invoked"\nexit 1\n')
            for name in ("onekvm-cli", "busctl", "journalctl", "dmesg", "opkg", "ip", "resolvectl", "lsblk", "findmnt", "mount", "v4l2-ctl", "lsusb", "udevadm"):
                script(name, "exit 0\n")
            collector = root / "collector"
            collector.write_text(SOURCE.with_name("collect-diagnostics").read_text().replace(
                "/usr/libexec/onekvm/capture-firmware-diagnostics", str(reader)))
            result = subprocess.run(["/bin/sh", str(collector)], env=dict(os.environ,
                TEST_ROOT=directory, PATH=f"{root}/bin:{os.environ['PATH']}",
                ONEKVM_DIAGNOSTICS_DIR=str(root / "out"), ONEKVM_DIAGNOSTICS_FIRMWARE="1"),
                text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((root / "flash-invoked").exists())
            services = (root / "services").read_text().splitlines()
            self.assertTrue(services)
            self.assertTrue(all(line.split()[0] in ("status", "show", "--failed") for line in services), services)
            archive = result.stdout.split("ONEKVM_DIAGNOSTICS_ARCHIVE=")[-1].strip()
            with zipfile.ZipFile(archive) as bundle:
                self.assertTrue(any(name.endswith("logs/onekvm.service.txt") for name in bundle.namelist()))
                note = next(name for name in bundle.namelist() if name.endswith("bridge-firmware/skipped.txt"))
                self.assertIn(b"keep OneKVM and video running", bundle.read(note))

if __name__ == "__main__":
    unittest.main()
