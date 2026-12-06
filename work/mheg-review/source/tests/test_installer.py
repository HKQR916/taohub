"""Run the real installer with mock Docker/APT/devices, never host mutations."""
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOCKS = r'''
record() { local item; printf '%s' "$1" >> "$TAOHUB_TEST_LOG"; shift; for item in "$@"; do printf '|%s' "$item" >> "$TAOHUB_TEST_LOG"; done; printf '\n' >> "$TAOHUB_TEST_LOG"; }
platform() { printf '%s' "${MOCK_OS:-Linux}"; }
machine() { printf '%s' "${MOCK_ARCH:-aarch64}"; }
os_id() { printf '%s' "${MOCK_DISTRO:-ubuntu}"; }
is_root() { [[ ${MOCK_ROOT:-1} == 1 ]]; }
elevate() { record sudo "$@"; }
sudo() { return 99; }
render_nodes() { local node; for node in ${MOCK_NODES:-}; do printf '%s\n' "$node"; done; }
intel_vendor() { [[ -n ${MOCK_INTEL:-} && "$1" == "$MOCK_INTEL" ]]; }
is_render_device() { [[ " ${MOCK_NODES:-} " == *" $1 "* && "$1" =~ ^/dev/dri/renderD[0-9]+$ ]]; }
render_gid() { printf '%s' "${MOCK_GID:-104}"; }
system_ffmpeg_ready() { [[ ${MOCK_SYSTEM_FFMPEG_READY:-0} == 1 ]]; }
command() {
 if [[ "$1" == -v ]]; then
  case "$2" in
   docker) [[ ${MOCK_DOCKER:-1} == 1 ]]; return ;;
   python3) [[ ${MOCK_PYTHON:-1} == 1 ]] || return 1 ;;
  esac
 fi
 builtin command "$@"
}
dpkg-query() { [[ ${MOCK_CE:-0} == 1 && "$*" == *docker-ce-cli* ]] && printf 'install ok installed'; return 0; }
apt-cache() {
 local item package; for item in "$@"; do package=$item; done
 if [[ ${MOCK_CANDIDATES:-1} == 0 || ${MOCK_UNIVERSE:-1} == 0 ]]; then printf '%s:\n  Candidate: (none)\n' "$package";
 else printf '%s:\n  Candidate: 2.40.3\n' "$package"; fi
}
apt-get() { record apt-get "$@"; if [[ "$1" == install ]]; then MOCK_DOCKER=1; MOCK_COMPOSE=1; MOCK_BUILDX=1; MOCK_PYTHON=1; fi; }
add-apt-repository() { record add-apt-repository "$@"; MOCK_UNIVERSE=1; }
systemctl() { record systemctl "$@"; [[ ${MOCK_SYSTEMD_FAIL:-0} == 0 ]] || return 1; MOCK_DAEMON=1; }
service() { record service "$@"; MOCK_DAEMON=1; }
docker() {
 record docker "$@"
 case "$1 ${2:-}" in
  'compose version') [[ ${MOCK_COMPOSE:-1} == 1 ]]; return ;;
  'buildx version') [[ ${MOCK_BUILDX:-1} == 1 ]]; return ;;
  'context inspect') printf '%s' "${MOCK_ENDPOINT:-unix:///var/run/docker.sock}"; return ;;
  'info '*) [[ ${MOCK_DAEMON:-1} == 1 ]]; return ;;
  'ps '*) if [[ ${MOCK_HTTPS_CONTAINER:-0} == 1 || ${MOCK_SYSTEM_CONTAINER:-0} == 1 || ${MOCK_AVS_CONTAINER:-0} == 1 || ${MOCK_ARIB_CONTAINER:-0} == 1 ]]; then printf 'fixture-container\n'; fi; return 0 ;;
  'inspect '*) if [[ ${MOCK_ARIB_CONTAINER:-0} == 1 ]]; then printf '/fixture/compose.yaml,/fixture/compose.system-ffmpeg.yaml,/fixture/compose.arib-fallback.yaml'; elif [[ ${MOCK_SYSTEM_CONTAINER:-0} == 1 ]]; then printf '/fixture/compose.yaml,/fixture/compose.system-ffmpeg.yaml'; elif [[ ${MOCK_AVS_CONTAINER:-0} == 1 ]]; then printf '/fixture/compose.yaml,/fixture/compose.avs.yaml'; else printf '/fixture/compose.yaml,/fixture/compose.https.yaml'; fi; return ;;
 esac
 local item
 if [[ "$1" == compose ]]; then
  record runtime "${RENDER_GID:-unset}" "${VAAPI_DEVICE:-unset}"
  for item in "$@"; do
   if [[ "$item" == config ]]; then return "${MOCK_CONFIG_EXIT:-0}"; fi
   if [[ "$item" == up ]]; then return "${MOCK_UP_EXIT:-0}"; fi
  done
  return 0
 fi
 return 91
}
'''


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='taohub-installer-')
        self.root = Path(self.temp.name) / 'project with spaces'
        self.root.mkdir()
        for file in ['install.sh', '.env.example', 'compose.yaml', 'compose.cpu.yaml',
                     'compose.https.yaml', 'Dockerfile', 'Dockerfile.cpu', 'server.py', 'web/index.html',
                     'compose.system-ffmpeg.yaml', 'Dockerfile.system-ffmpeg', 'system-ffmpeg/ffmpeg', 'system-ffmpeg/ffprobe',
                     'compose.arib-fallback.yaml', 'system-ffmpeg/arib-router',
                     'compose.avs.yaml', 'patches/ffmpeg-avs-plus.patch', 'patches/avs-plus-SOURCE.json']:
            target = self.root / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, target)
        self.log = Path(self.temp.name) / 'calls.log'

    def tearDown(self):
        self.temp.cleanup()

    def run_installer(self, *args, **settings):
        script = 'source ' + shlex.quote(str(self.root / 'install.sh')) + '\n' + MOCKS + '\nmain "$@"\n'
        environment = {**os.environ, 'TAOHUB_TEST_LOG': str(self.log)}
        environment.pop('DOCKER_HOST', None)
        environment.pop('DOCKER_CONTEXT', None)
        environment.update({key: str(value) for key, value in settings.items()})
        result = subprocess.run(['bash', '-c', script, 'installer-test', *args],
                                cwd=self.temp.name, env=environment, capture_output=True, text=True, timeout=15)
        self.calls = self.log.read_text() if self.log.exists() else ''
        return result

    def assertSuccess(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr + self.calls)

    def test_arib_fallback_keeps_host_overlay_and_is_preserved_on_update(self):
        settings=dict(MOCK_ARCH='x86_64',MOCK_NODES='/dev/dri/renderD128',
                      MOCK_INTEL='/dev/dri/renderD128',MOCK_SYSTEM_FFMPEG_READY=1)
        result=self.run_installer('--arib-fallback','--skip-packages',**settings)
        self.assertSuccess(result)
        self.assertIn('compose.system-ffmpeg.yaml',self.calls)
        self.assertIn('compose.arib-fallback.yaml',self.calls)
        self.assertLess(self.calls.rfind('compose.system-ffmpeg.yaml'),self.calls.rfind('compose.arib-fallback.yaml'))
        result=self.run_installer('--skip-packages',MOCK_ARIB_CONTAINER=1,**settings)
        self.assertSuccess(result)
        self.assertIn('compose.arib-fallback.yaml',self.calls)

    def test_fresh_arm_installs_ubuntu_tools_and_starts_cpu_without_gpu(self):
        result = self.run_installer(MOCK_DOCKER=0, MOCK_COMPOSE=0, MOCK_BUILDX=0, MOCK_PYTHON=0)
        self.assertSuccess(result)
        self.assertIn('docker.io|docker-compose-v2|docker-buildx|python3', self.calls)
        self.assertIn('--no-remove', self.calls)
        self.assertIn('compose.cpu.yaml|up|-d|--build', self.calls)
        self.assertIn('ENCODER=cpu', (self.root / '.env').read_text())
        self.assertNotIn('RENDER_GID=104', (self.root / '.env').read_text())
        self.assertEqual(stat.S_IMODE((self.root / '.env').stat().st_mode), 0o600)

    def test_intel_node_and_actual_gid_override_inherited_old_values(self):
        result = self.run_installer(MOCK_NODES='/dev/dri/renderD128 /dev/dri/renderD129',
                                    MOCK_INTEL='/dev/dri/renderD129', RENDER_GID=999, VAAPI_DEVICE='/dev/dri/renderD128')
        self.assertSuccess(result)
        self.assertIn('runtime|104|/dev/dri/renderD129', self.calls)
        self.assertIn('RENDER_GID=104', (self.root / '.env').read_text())
        self.assertIn('compose.yaml|up|-d|--build', self.calls)
        self.assertNotIn('apt-get', self.calls)

    def test_existing_credentials_are_not_evaluated_and_rerun_is_idempotent(self):
        sentinel = self.root / 'must not exist'
        original = "TVH_URL=http://private.test:9981\nTVH_PASSWORD='$(touch " + str(sentinel) + ")\nENCODER=inside_password'\nCUSTOM=value\n"
        (self.root / '.env').write_text(original)
        first = self.run_installer('--cpu', '--prepare-only')
        self.assertSuccess(first)
        updated = (self.root / '.env').read_bytes()
        self.assertTrue(updated.startswith(original.encode()))
        backups = list(self.root.glob('.env.bak.*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), original)
        self.assertEqual(stat.S_IMODE(backups[0].stat().st_mode), 0o600)
        self.assertFalse(sentinel.exists())
        self.assertNotIn('private.test', first.stdout + first.stderr)
        self.assertSuccess(self.run_installer('--cpu', '--prepare-only'))
        self.assertEqual((self.root / '.env').read_bytes(), updated)
        self.assertEqual(len(list(self.root.glob('.env.bak.*'))), 1)

    def test_force_cpu_skips_available_intel(self):
        result = self.run_installer('--cpu', MOCK_NODES='/dev/dri/renderD128', MOCK_INTEL='/dev/dri/renderD128')
        self.assertSuccess(result)
        self.assertIn('compose.cpu.yaml|up|-d|--build', self.calls)

    def test_non_intel_gpu_uses_cpu_and_forced_intel_stops_without_writes(self):
        result = self.run_installer('--intel', MOCK_NODES='/dev/dri/renderD128')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / '.env').exists())
        self.assertNotIn('apt-get', self.calls)
        self.assertSuccess(self.run_installer(MOCK_NODES='/dev/dri/renderD128'))
        self.assertIn('compose.cpu.yaml|up|-d|--build', self.calls)

    def test_prepare_only_checks_config_but_never_starts_application(self):
        self.assertSuccess(self.run_installer('--prepare-only'))
        self.assertIn('|config|--quiet', self.calls)
        self.assertNotIn('|up|', self.calls)

    def test_check_is_read_only_and_reports_missing_tools(self):
        result = self.run_installer('--check', MOCK_COMPOSE=0, MOCK_BUILDX=0, MOCK_DAEMON=0)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / '.env').exists())
        self.assertNotIn('apt-get', self.calls)
        self.assertNotIn('systemctl', self.calls)
        self.assertNotIn('|up|', self.calls)

    def test_skip_packages_missing_plugin_stops_without_changes(self):
        result = self.run_installer('--skip-packages', MOCK_COMPOSE=0)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('apt-get', self.calls)
        self.assertFalse((self.root / '.env').exists())

    def test_docker_ce_uses_matching_plugins(self):
        result = self.run_installer(MOCK_CE=1, MOCK_COMPOSE=0, MOCK_BUILDX=0)
        self.assertSuccess(result)
        self.assertIn('docker-compose-plugin|docker-buildx-plugin', self.calls)
        self.assertNotIn('|docker.io', self.calls)

    def test_missing_ubuntu_candidates_enable_universe_once(self):
        result = self.run_installer(MOCK_COMPOSE=0, MOCK_UNIVERSE=0)
        self.assertSuccess(result)
        self.assertEqual(self.calls.count('add-apt-repository|-y|universe'), 1)

    def test_missing_ce_repository_stops_without_switching_package_families(self):
        result = self.run_installer(MOCK_CE=1, MOCK_COMPOSE=0, MOCK_CANDIDATES=0)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('add-apt-repository', self.calls)
        self.assertNotIn('apt-get|install', self.calls)
        self.assertFalse((self.root / '.env').exists())

    def test_stopped_local_daemon_is_started(self):
        self.assertSuccess(self.run_installer(MOCK_DAEMON=0))
        self.assertIn('systemctl|enable|--now|docker', self.calls)

    def test_service_fallback_for_host_without_working_systemd(self):
        self.assertSuccess(self.run_installer(MOCK_DAEMON=0, MOCK_SYSTEMD_FAIL=1))
        self.assertIn('service|docker|start', self.calls)

    def test_remote_daemon_is_not_used_for_local_gpu_deployment(self):
        result = self.run_installer(MOCK_ENDPOINT='ssh://fixture.test')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('systemctl', self.calls)
        self.assertFalse((self.root / '.env').exists())

    def test_remote_context_cannot_hide_behind_a_local_docker_host(self):
        result = self.run_installer(MOCK_ENDPOINT='ssh://fixture.test', DOCKER_CONTEXT='remote-fixture',
                                    DOCKER_HOST='unix:///var/run/docker.sock')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('systemctl', self.calls)
        self.assertNotIn('docker|info', self.calls)
        self.assertFalse((self.root / '.env').exists())

    def test_existing_https_container_keeps_https_override(self):
        self.assertSuccess(self.run_installer(MOCK_HTTPS_CONTAINER=1))
        self.assertIn('compose.https.yaml|config|--quiet', self.calls)

    def test_avs_decoder_choice_is_explicit_preserved_and_read_only_in_check(self):
        self.assertSuccess(self.run_installer('--avs-plus', '--prepare-only'))
        self.assertIn('compose.avs.yaml|config|--quiet', self.calls)
        self.assertNotIn('|up|', self.calls)
        self.log.unlink()
        self.assertSuccess(self.run_installer(MOCK_AVS_CONTAINER=1))
        self.assertIn('compose.avs.yaml|up|-d|--build', self.calls)
        self.log.unlink()
        self.assertSuccess(self.run_installer('--check', MOCK_AVS_CONTAINER=1))
        self.assertIn('compose.avs.yaml|config|--quiet', self.calls)
        self.assertNotIn('|up|', self.calls)

    def test_incompatible_media_choices_stop_before_build(self):
        result = self.run_installer('--avs-plus', '--system-ffmpeg')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / '.env').exists())
        self.assertFalse(self.log.exists())
        result = self.run_installer('--avs-plus', MOCK_SYSTEM_CONTAINER=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('|up|', self.calls)

    def test_existing_tls_paths_enable_https_but_empty_quoted_paths_do_not(self):
        (self.root / '.env').write_text('TLS_CERT_PATH=""\nTLS_KEY_PATH=\'\'\n')
        self.assertSuccess(self.run_installer('--prepare-only'))
        self.assertNotIn('compose.https.yaml|config', self.calls)
        self.log.unlink()
        (self.root / '.env').write_text("TLS_CERT_PATH='/fixture/server.crt'\nTLS_KEY_PATH='/fixture/server.key'\n")
        self.assertSuccess(self.run_installer('--prepare-only'))
        self.assertIn('compose.https.yaml|config|--quiet', self.calls)

    def test_unquoted_empty_tls_paths_do_not_turn_on_https(self):
        (self.root / '.env').write_text('TLS_CERT_PATH=\nTLS_KEY_PATH=\nCUSTOM=value\n')
        self.assertSuccess(self.run_installer('--prepare-only'))
        self.assertNotIn('compose.https.yaml|config', self.calls)

    def test_check_validates_existing_config_without_mutating_env(self):
        original = b'ENCODER=cpu\n'
        (self.root / '.env').write_bytes(original)
        result = self.run_installer('--cpu', '--check', MOCK_CONFIG_EXIT=9)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('|config|--quiet', self.calls)
        self.assertNotIn('|up|', self.calls)
        self.assertNotIn('apt-get', self.calls)
        self.assertEqual((self.root / '.env').read_bytes(), original)

    def test_compose_validation_failure_never_builds_or_starts(self):
        result = self.run_installer(MOCK_CONFIG_EXIT=9)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('|up|', self.calls)

    def test_build_failure_does_not_announce_started(self):
        result = self.run_installer(MOCK_UP_EXIT=9)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('Compose has started', result.stdout)

    def test_sudo_keeps_original_flags(self):
        result = self.run_installer('--cpu', '--prepare-only', '--https', MOCK_ROOT=0)
        self.assertSuccess(result)
        self.assertIn('sudo|--cpu|--prepare-only|--https', self.calls)
        self.assertFalse((self.root / '.env').exists())

    def test_malformed_managed_block_leaves_original_file_untouched(self):
        original = b'TVH_PASSWORD=fixture\n# BEGIN TAOHUB INSTALLER SETTINGS\nENCODER=cpu\n'
        (self.root / '.env').write_bytes(original)
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.root / '.env').read_bytes(), original)
        self.assertFalse(list(self.root.glob('.env.bak.*')))

    def test_symlinked_env_is_not_replaced(self):
        target = Path(self.temp.name) / 'shared.env'
        target.write_text('PRIVATE=fixture\n')
        (self.root / '.env').symlink_to(target)
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue((self.root / '.env').is_symlink())
        self.assertEqual(target.read_text(), 'PRIVATE=fixture\n')

    def test_mode_change_replaces_managed_block_once(self):
        self.assertSuccess(self.run_installer('--cpu', '--prepare-only'))
        self.assertSuccess(self.run_installer('--intel', '--prepare-only', MOCK_NODES='/dev/dri/renderD128', MOCK_INTEL='/dev/dri/renderD128'))
        data = (self.root / '.env').read_text()
        self.assertEqual(data.count('# BEGIN TAOHUB INSTALLER SETTINGS'), 1)
        self.assertIn('ENCODER=vaapi\nVAAPI_DEVICE=/dev/dri/renderD128\nRENDER_GID=104', data)

    def test_invalid_device_and_mode_are_rejected(self):
        self.assertNotEqual(self.run_installer('--mode', 'amd').returncode, 0)
        self.assertNotEqual(self.run_installer('--cpu', '--device', '/dev/dri/renderD128').returncode, 0)
        self.assertNotEqual(self.run_installer('--device', '/tmp/renderD128').returncode, 0)
        self.assertFalse((self.root / '.env').exists())

    def test_help_works_without_linux_or_root(self):
        result = self.run_installer('--help', MOCK_OS='Darwin', MOCK_ROOT=0)
        self.assertSuccess(result)
        self.assertIn('--prepare-only', result.stdout)
        self.assertFalse(self.log.exists())

    def test_system_ffmpeg_overlay_is_explicit_or_preserved_on_update(self):
        result=self.run_installer('--system-ffmpeg','--prepare-only',MOCK_ARCH='x86_64',MOCK_SYSTEM_FFMPEG_READY=1)
        self.assertSuccess(result)
        self.assertIn('compose.system-ffmpeg.yaml|config|--quiet',self.calls)
        self.assertNotIn('|up|',self.calls)
        result=self.run_installer(MOCK_ARCH='x86_64',MOCK_SYSTEM_FFMPEG_READY=1,MOCK_SYSTEM_CONTAINER=1)
        self.assertSuccess(result)
        self.assertIn('compose.system-ffmpeg.yaml|up|-d|--build',self.calls)

    def test_system_ffmpeg_overlay_rejects_missing_host_runtime_or_arm(self):
        for env in [dict(MOCK_ARCH='aarch64',MOCK_SYSTEM_FFMPEG_READY=1),dict(MOCK_ARCH='x86_64',MOCK_SYSTEM_FFMPEG_READY=0)]:
            result=self.run_installer('--system-ffmpeg',**env)
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn('|up|',self.calls)


if __name__ == '__main__':
    unittest.main()
