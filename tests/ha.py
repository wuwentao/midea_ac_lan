"""Version-compatible imports for Home Assistant's shared test harness."""

try:
    from pytest_homeassistant.common import (
        MockConfigEntry,
        async_fire_time_changed,
        get_test_config_dir,
    )
except ImportError:
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        async_fire_time_changed,
        get_test_config_dir,
    )

__all__ = ["MockConfigEntry", "async_fire_time_changed", "get_test_config_dir"]
