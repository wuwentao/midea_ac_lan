"""Replay C1 group 5 into the Home Assistant diagnostic sensors."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import Mock, patch

import pytest
import voluptuous as vol
from homeassistant.components.sensor import (
    ATTR_STATE_CLASS,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    CONF_SENSORS,
    REVOLUTIONS_PER_MINUTE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from midealan.crc8 import calculate
from midealan.device import ProtocolVersion
from midealan.devices.ac import MideaACDevice
from midealan.message import MessageBase

from custom_components.midea_ac_lan.sensor import MideaTransientSensor
from tests.conftest import TEST_DEVICE_ID, setup_integration
from tests.ha import MockConfigEntry

pytestmark = pytest.mark.usefixtures(
    "enable_integration",
    "mock_device_selector",
    "group5_platforms",
)

HOURS = "compressor_cumulative_hours"
PHASE = "defrost_phase"
FAN = "outdoor_fan_target_speed"
ACTUAL_FAN = "outdoor_fan_actual_speed"
RUNTIME = "compressor_current_runtime"
DEFROST = "defrosting"
HOURS_ENTITY = f"sensor.{TEST_DEVICE_ID}_{HOURS}"
PHASE_ENTITY = f"sensor.{TEST_DEVICE_ID}_{PHASE}"
FAN_ENTITY = f"sensor.{TEST_DEVICE_ID}_{FAN}"
ACTUAL_FAN_ENTITY = f"sensor.{TEST_DEVICE_ID}_{ACTUAL_FAN}"
RUNTIME_ENTITY = f"sensor.{TEST_DEVICE_ID}_{RUNTIME}"
DEFROST_ENTITY = f"binary_sensor.{TEST_DEVICE_ID}_{DEFROST}"


def _reported_value(key: str, raw: int) -> int | str:
    """Return the public library value for a diagnostic register."""
    if key == PHASE:
        return ("inactive", "starting", "active", "ending")[raw]
    return raw


@pytest.fixture
def group5_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    """Load only the two platforms involved in C1 group 5."""
    monkeypatch.setattr(
        "custom_components.midea_ac_lan.ALL_PLATFORM",
        [Platform.SENSOR, Platform.BINARY_SENSOR],
    )


@pytest.mark.parametrize("present", [True, False])
async def test_group5_options_and_required_attributes(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    present: bool,
) -> None:
    """Offer initialized fields before the first report, but skip absent keys."""
    selection = [HOURS, PHASE, FAN, RUNTIME, ACTUAL_FAN]
    if present:
        mock_device.attributes.update(
            {HOURS: None, PHASE: None, FAN: None, RUNTIME: None, ACTUAL_FAN: None},
        )
    await setup_integration(hass, config_entry)
    for entity_id in (
        HOURS_ENTITY,
        PHASE_ENTITY,
        FAN_ENTITY,
        RUNTIME_ENTITY,
        ACTUAL_FAN_ENTITY,
    ):
        assert hass.states.get(entity_id) is None

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    if present:
        assert (
            result["data_schema"]({CONF_SENSORS: selection})[CONF_SENSORS] == selection
        )
    else:
        with pytest.raises(vol.Invalid):
            result["data_schema"]({CONF_SENSORS: selection})

    mock_device.notify_update(
        {HOURS: 4759, PHASE: "inactive", FAN: 0, RUNTIME: 0, ACTUAL_FAN: 0},
    )
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["data_schema"]({CONF_SENSORS: selection})[CONF_SENSORS] == selection
    for entity_id in (
        HOURS_ENTITY,
        PHASE_ENTITY,
        FAN_ENTITY,
        RUNTIME_ENTITY,
        ACTUAL_FAN_ENTITY,
    ):
        assert hass.states.get(entity_id) is None


async def test_group5_selection_on_older_library(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """Skip saved selections if the installed library exposes neither field."""
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SENSORS: [HOURS, PHASE, FAN, RUNTIME, ACTUAL_FAN]},
    )
    await setup_integration(hass, config_entry)
    registry = er.async_get(hass)
    assert registry.async_get(HOURS_ENTITY) is None
    assert registry.async_get(PHASE_ENTITY) is None
    assert registry.async_get(FAN_ENTITY) is None
    assert registry.async_get(RUNTIME_ENTITY) is None
    assert registry.async_get(ACTUAL_FAN_ENTITY) is None


@pytest.mark.parametrize("model", ["00000Q11", "00000Q13", "unknown"])
@pytest.mark.parametrize(
    ("subtype", "initial_hours", "running_hours", "frames"),
    [
        (
            0,
            4635,
            4636,
            (
                "aa20ac00000000000203c12101450054b03564000000000d1b1200cc9c00015671",
                "aa20ac00000000000203c1210145004eb0356700010000001c1200cc9c0001b124",
                "aa20ac00000000000203c1210145004eb0350000020000031c1200cc9c00015bdd",
                "aa20ac00000000000203c1210145004eb0356400030000001c1200cc9c0001f2e4",
            ),
        ),
        (
            44204,
            4759,
            4760,
            (
                "aa20ac00000000000203c12101450048cb32640000000022971200c69600019a9c",
                "aa20ac00000000000203c12101450048cb32640001000000981200c69600012333",
                "aa20ac00000000000203c12101450048cb32000002000002981200c69600017a3d",
                "aa20ac00000000000203c12101450048cb32640003000000981200c696000190c4",
            ),
        ),
    ],
)
async def test_group5_original_frame_updates(  # ruff: ignore[too-many-statements]
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    model: str,
    subtype: int,
    initial_hours: int,
    running_hours: int,
    frames: tuple[str, ...],
) -> None:
    """Use the real offline decoder and the integration's normal HA callbacks."""
    decoder = MideaACDevice(
        device_id=TEST_DEVICE_ID,
        name="Test appliance",
        ip_address="192.0.2.10",
        port=6444,
        device_protocol=ProtocolVersion.V2,
        model=model,
        subtype=subtype,
        customize="{}",
        key="",
        token="",
    )
    keys = (HOURS, PHASE, FAN, RUNTIME, DEFROST)
    mock_device.attributes.update({key: decoder.attributes[key] for key in keys})
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SENSORS: list(keys)},
    )
    await setup_integration(hass, config_entry)

    registry = er.async_get(hass)
    for entity_id in (HOURS_ENTITY, PHASE_ENTITY, FAN_ENTITY, RUNTIME_ENTITY):
        assert (
            registry.async_get(entity_id).entity_category == EntityCategory.DIAGNOSTIC
        )
        assert hass.states.get(entity_id).state == STATE_UNKNOWN

    for phase, frame in enumerate(frames):
        mock_device.notify_update(decoder.process_message(bytes.fromhex(frame)))
        await hass.async_block_till_done()
        hours_state = hass.states.get(HOURS_ENTITY)
        phase_state = hass.states.get(PHASE_ENTITY)
        fan_state = hass.states.get(FAN_ENTITY)
        runtime_state = hass.states.get(RUNTIME_ENTITY)
        runtime_values = (832, 0, 192, 0) if subtype == 0 else (2176, 0, 128, 0)
        assert runtime_state.state == str(runtime_values[phase])
        assert runtime_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfTime.SECONDS
        assert ATTR_STATE_CLASS not in runtime_state.attributes
        expected_fan = (800, 824 if subtype == 0 else 800, 0, 800)
        assert fan_state.state == str(expected_fan[phase])
        assert fan_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == REVOLUTIONS_PER_MINUTE
        assert hours_state.state == str(running_hours if phase else initial_hours)
        assert hours_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfTime.HOURS
        assert hours_state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.DURATION
        assert ATTR_STATE_CLASS not in hours_state.attributes
        assert phase_state.state == ("inactive", "starting", "active", "ending")[phase]
        assert phase_state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.ENUM
        assert phase_state.attributes["options"] == [
            "inactive",
            "starting",
            "active",
            "ending",
        ]
        assert ATTR_STATE_CLASS not in phase_state.attributes
        assert ATTR_UNIT_OF_MEASUREMENT not in phase_state.attributes
        assert hass.states.get(DEFROST_ENTITY).state == (
            STATE_ON if phase else STATE_OFF
        )

    # A short C1-45 can update the legacy boolean but omits both diagnostics.
    on_wire = bytes.fromhex(frames[0])
    short_report = decoder.process_message(on_wire[:21] + bytes(1))
    assert HOURS not in short_report
    assert PHASE not in short_report
    assert FAN not in short_report
    assert RUNTIME not in short_report
    mock_device.notify_update(short_report)
    await hass.async_block_till_done()
    assert hass.states.get(HOURS_ENTITY).state == str(running_hours)
    assert hass.states.get(PHASE_ENTITY).state == "ending"
    assert hass.states.get(FAN_ENTITY).state == "800"
    assert hass.states.get(RUNTIME_ENTITY).state == "0"
    assert hass.states.get(DEFROST_ENTITY).state == STATE_OFF

    # An unrecognized phase and hours word in a full body clear both sensors.
    unknown = bytearray(on_wire)
    unknown[20] = 0xFF
    unknown[23] = 0xFF
    unknown[24:26] = b"\xff\xff"
    unknown[-2] = calculate(unknown[10:-2])
    unknown[-1] = MessageBase.checksum(unknown[1:-1])
    mock_device.notify_update(decoder.process_message(bytes(unknown)))
    await hass.async_block_till_done()
    assert hass.states.get(HOURS_ENTITY).state == STATE_UNKNOWN
    assert hass.states.get(PHASE_ENTITY).state == STATE_UNKNOWN
    assert hass.states.get(DEFROST_ENTITY).state == STATE_ON
    assert hass.states.get(RUNTIME_ENTITY).state == "16320"

    mock_device.notify_update({"available": False})
    await hass.async_block_till_done()
    assert hass.states.get(HOURS_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(PHASE_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(FAN_ENTITY).state == STATE_UNAVAILABLE
    mock_device.notify_update({"available": True, **decoder.process_message(on_wire)})
    await hass.async_block_till_done()
    assert hass.states.get(HOURS_ENTITY).state == str(initial_hours)
    assert hass.states.get(PHASE_ENTITY).state == "inactive"
    assert hass.states.get(DEFROST_ENTITY).state == STATE_OFF


@pytest.mark.parametrize(
    ("key", "entity_id"),
    [
        (PHASE, PHASE_ENTITY),
        (FAN, FAN_ENTITY),
        (RUNTIME, RUNTIME_ENTITY),
        (ACTUAL_FAN, ACTUAL_FAN_ENTITY),
    ],
)
async def test_group5_transient_value_expiry_and_recovery(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    key: str,
    entity_id: str,
) -> None:
    """Expire the selected transient value despite unrelated reports."""
    mock_device.attributes.update({HOURS: 4759, key: _reported_value(key, 2)})
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SENSORS: [HOURS, key], "refresh_interval": 40},
    )
    await setup_integration(hass, config_entry)
    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    assert hass.states.get(HOURS_ENTITY).state == "4759"

    with patch("custom_components.midea_ac_lan.sensor.async_call_later") as arm:
        mock_device.notify_update({key: _reported_value(key, 2)})
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == (
            "active" if entity_id == PHASE_ENTITY else "2"
        )
        assert arm.call_args.args[:2] == (hass, 80)

        mock_device.notify_update({key: _reported_value(key, 2)})
        arm.return_value.assert_called_once_with()
        mock_device.notify_update({DEFROST: True})
        assert arm.call_count == 2

        arm.call_args.args[2](datetime.now(UTC))
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == STATE_UNKNOWN
        assert hass.states.get(HOURS_ENTITY).state == "4759"

        mock_device.notify_update({key: _reported_value(key, 0)})
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == (
            "inactive" if entity_id == PHASE_ENTITY else "0"
        )
        mock_device.notify_update({key: None})
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == STATE_UNKNOWN
        mock_device.notify_update({key: _reported_value(key, 0)})
        mock_device.notify_update({"available": False})
        mock_device.notify_update({"available": True})
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == STATE_UNKNOWN
        assert hass.states.get(HOURS_ENTITY).state == "4759"

        mock_device.notify_update({key: _reported_value(key, 1)})
        assert await hass.config_entries.async_unload(config_entry.entry_id)
        assert arm.return_value.call_count == 4


@pytest.mark.parametrize(
    ("key", "entity_id"),
    [
        (PHASE, PHASE_ENTITY),
        (FAN, FAN_ENTITY),
        (RUNTIME, RUNTIME_ENTITY),
        (ACTUAL_FAN, ACTUAL_FAN_ENTITY),
    ],
)
async def test_group5_executor_callback(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
    key: str,
    entity_id: str,
) -> None:
    """Keep timer creation and cancellation on HA's loop for off-loop updates."""
    mock_device.attributes[key] = None
    hass.config_entries.async_update_entry(
        config_entry,
        options={CONF_SENSORS: [key]},
    )
    await setup_integration(hass, config_entry)
    previous_debug = hass.loop.get_debug()
    hass.loop.set_debug(True)
    try:
        await hass.async_add_executor_job(
            mock_device.notify_update,
            {key: _reported_value(key, 1)},
        )
        await _wait_for_group5_state(
            hass,
            entity_id,
            "starting" if entity_id == PHASE_ENTITY else "1",
        )

        await hass.async_add_executor_job(
            mock_device.notify_update,
            {"available": False},
        )
        await _wait_for_group5_state(hass, entity_id, STATE_UNAVAILABLE)

        await hass.async_add_executor_job(
            mock_device.notify_update,
            {"available": True},
        )
        await _wait_for_group5_state(hass, entity_id, STATE_UNKNOWN)
    finally:
        hass.loop.set_debug(previous_debug)


async def _wait_for_group5_state(
    hass: HomeAssistant,
    entity_id: str,
    expected: str,
) -> None:
    """Allow a thread-safe device callback to reach the HA state machine."""
    for _ in range(20):
        await hass.async_block_till_done()
        if hass.states.get(entity_id).state == expected:
            return
        await asyncio.sleep(0.01)
    assert hass.states.get(entity_id).state == expected


async def test_group5_queued_update_after_removal(
    hass: HomeAssistant,
    mock_device: Mock,
) -> None:
    """Do not rearm a removed entity from a report already queued to HA."""
    sensor = MideaTransientSensor(mock_device, PHASE, 60)
    sensor.update_state({PHASE: "starting"})
    sensor.hass = hass
    sensor._active = True
    sensor.schedule_update_ha_state = Mock()
    with patch("custom_components.midea_ac_lan.sensor.async_call_later") as arm:
        hass.add_job(sensor._async_update_state, {PHASE: "starting"})
        sensor._active = False
        await hass.async_block_till_done()
        arm.assert_not_called()
    assert sensor.native_value is None


async def test_q11_outdoor_fan_actual_speed(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_device: Mock,
) -> None:
    """Offer the opted-in sensor before a reply and expire stale reports."""
    key = "outdoor_fan_actual_speed"
    entity_id = f"sensor.{TEST_DEVICE_ID}_{key}"
    mock_device.attributes[key] = None
    hass.config_entries.async_update_entry(config_entry, options={CONF_SENSORS: [key]})
    await setup_integration(hass, config_entry)
    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    registry_entry = er.async_get(hass).async_get(entity_id)
    assert registry_entry.entity_category == EntityCategory.DIAGNOSTIC

    with patch("custom_components.midea_ac_lan.sensor.async_call_later") as later:
        for value in (792, 0):
            await hass.async_add_executor_job(mock_device.notify_update, {key: value})
            await _wait_for_group5_state(hass, entity_id, str(value))
            state = hass.states.get(entity_id)
            assert state.attributes[ATTR_UNIT_OF_MEASUREMENT] == REVOLUTIONS_PER_MINUTE
            assert state.attributes[ATTR_STATE_CLASS] == SensorStateClass.MEASUREMENT
        assert later.call_count == 2

        mock_device.notify_update({FAN: 800, PHASE: "inactive"})
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "0"
        assert later.call_count == 2
        later.call_args.args[2](datetime.now(UTC))
        await _wait_for_group5_state(hass, entity_id, STATE_UNKNOWN)

        mock_device.notify_update({key: 792})
        await _wait_for_group5_state(hass, entity_id, "792")
        mock_device.notify_update({key: None})
        await _wait_for_group5_state(hass, entity_id, STATE_UNKNOWN)
        mock_device.notify_update({key: 0})
        await _wait_for_group5_state(hass, entity_id, "0")
        mock_device.notify_update({"available": False})
        await _wait_for_group5_state(hass, entity_id, STATE_UNAVAILABLE)
        mock_device.notify_update({"available": True})
        await _wait_for_group5_state(hass, entity_id, STATE_UNKNOWN)
