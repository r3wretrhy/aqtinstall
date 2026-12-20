import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from aqt.archives import TargetConfig
from aqt.exceptions import UpdaterError
from aqt.helper import Settings
from aqt.updater import Updater, android_ndk_host


@pytest.fixture(autouse=True)
def setup_settings():
    Settings.load_settings()


@pytest.mark.parametrize(
    "target_config, expected_err_pattern",
    (
        (
            TargetConfig("5.15.2", "winrt", "win64_msvc2019_winrt_x86", "windows"),
            re.compile(
                r"Updater caused an IO error: .*No such file or directory: "
                # '.*' wildcard used to match path separators on windows/*nix
                r".*5\.15\.2.*winrt_x86_msvc2019.*bin.*qt.conf.*"
            ),
        ),
        (
            TargetConfig("5.15.2", "desktop", "win64_msvc2019_64", "windows"),
            re.compile(
                r"Updater caused an IO error: .*No such file or directory: "
                # '.*' wildcard used to match path separators on windows/*nix
                r".*5\.15\.2.*msvc2019_64.*bin.*qt.conf.*"
            ),
        ),
    ),
)
def test_updater_update_license_io_error(monkeypatch, target_config: TargetConfig, expected_err_pattern: re.Pattern):
    """
    All of these tests will raise IOError when they attempt to patch the license file.
    """
    with pytest.raises(UpdaterError) as err:
        with TemporaryDirectory() as empty_dir:
            # Try to update a Qt installation that does not exist
            Updater.update(target_config, base_path=Path(empty_dir), installed_desktop_arch_dir=None)
    assert err.type == UpdaterError
    err_msg = format(err.value)
    assert expected_err_pattern.match(err_msg)


@pytest.mark.parametrize(
    "os_name, expected_host",
    (
        ("linux", "linux-x86_64"),
        ("mac", "darwin-x86_64"),
        ("windows", "windows-x86_64"),
        ("linux_arm64", "linux-arm64"),
    ),
)
def test_patch_qdevice_ndk_host(os_name, expected_host):
    assert android_ndk_host(os_name) == expected_host
    with TemporaryDirectory() as temp_dir:
        qdevice = Path(temp_dir) / "6.8.0" / "android_arm64_v8a" / "mkspecs" / "qdevice.pri"
        qdevice.parent.mkdir(parents=True)
        qdevice.write_text(
            "DEFAULT_ANDROID_SDK_ROOT = /opt/android\n"
            "DEFAULT_ANDROID_NDK_HOST = mac-x86_64\n"
            "DEFAULT_ANDROID_PLATFORM = android-31\n"
        )
        Updater(Path(temp_dir), None).patch_qdevice_file(temp_dir, "6.8.0", "android_arm64_v8a", os_name)
        text = qdevice.read_text()
        assert f"DEFAULT_ANDROID_NDK_HOST = {expected_host}\n" in text
        assert "DEFAULT_ANDROID_SDK_ROOT = /opt/android\n" in text
        assert "DEFAULT_ANDROID_PLATFORM = android-31\n" in text
