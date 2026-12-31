"""Verify the AC integration dependency preserves the IR Follow Me state."""

from unittest.mock import patch

from midealan.const import ProtocolVersion
from midealan.devices.ac import DeviceAttributes, MideaACDevice
from midealan.devices.ac.message import StateSet
from midealan.message import MessageBase


def _c0_response(body: bytes | bytearray) -> bytes:
    """Wrap a C0 status body in a valid AC query response frame."""
    header = bytearray([0xAA, 0, 0xAC, 0, 0, 0, 0, 0, 1, 3])
    header[1] = len(header) + len(body)
    frame = header + body
    frame.append(MessageBase.checksum(frame[1:]))
    return bytes(frame)


def test_target_temperature_write_preserves_ir_follow_me() -> None:
    """Retain C0 byte 8 bit 0x80 through the climate command's full-state set."""
    device = MideaACDevice(
        name="Rotenso Ukura",
        device_id=1,
        ip_address="192.0.2.10",
        port=6444,
        token=bytes([0xAA]).hex(),
        key=bytes([0xBB]).hex(),
        device_protocol=ProtocolVersion.V1,
        model="00000Q18",
        subtype=44204,
        customize="",
    )
    status = bytearray.fromhex("c00185507f7f00308000005e3000000000000000000000c3")
    device.process_message(_c0_response(status))

    with patch.object(device, "build_send") as send:
        device.set_target_temperature(20, mode=None)

    message = send.call_args.args[0]
    assert isinstance(message, StateSet)
    assert device.get_attribute(DeviceAttributes.follow_me) is True
    assert message.body[8] & 0x80
