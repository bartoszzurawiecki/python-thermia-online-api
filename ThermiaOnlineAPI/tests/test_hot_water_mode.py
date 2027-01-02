import pytest

from .. import Thermia
from ..exceptions.NetworkException import NetworkException
from .setup import THERMIA_TEST_URL, __mock_auth_requests, __mock_data_requests

HOT_WATER_MODE_REGISTER_ID = 114185

# From a Calibra Cool 7 BW with firmware 18.0.1, not in the debug files
CALIBRA_HOT_WATER_MODE_REGISTER = {
    "registerId": 115709,
    "registerName": "REG_SER_HOT_WATER_MODE",
    "registerValue": 4.0,
    "minValue": None,
    "maxValue": None,
    "step": 1.0,
    "isReadOnly": False,
    "valueNames": [
        {"name": "REG_VALUE_MODE_LOW", "value": 2, "visible": False},
        {"name": "REG_VALUE_MODE_ECONOMY", "value": 3, "visible": True},
        {"name": "REG_VALUE_MODE_NORMAL", "value": 4, "visible": True},
        {"name": "REG_VALUE_MODE_COMFORT", "value": 5, "visible": True},
    ],
}


def setup_heat_pump(
    requests_mock, test_data_file, write_status_code=200, extra_registers=()
):
    __mock_auth_requests(requests_mock)
    test_data = __mock_data_requests(requests_mock, test_data_file)
    requests_mock.get(
        f"{THERMIA_TEST_URL}/api/v1/Registers/Installations/test-id/Groups/REG_GROUP_HOT_WATER",
        json=[*test_data["groups"]["REG_GROUP_HOT_WATER"], *extra_registers],
    )
    register_write = requests_mock.post(
        f"{THERMIA_TEST_URL}/api/v1/Registers/Installations/test-id/Registers",
        status_code=write_status_code,
    )

    return Thermia("username", "password").heat_pumps[0], register_write


def test_hot_water_mode(requests_mock):
    heat_pump, _ = setup_heat_pump(requests_mock, "iTec_XTR.txt")

    assert heat_pump.hot_water_mode == "COMFORT"
    assert heat_pump.available_hot_water_modes == ["COMFORT", "ECONOMY", "AWAY"]


@pytest.mark.parametrize("mode, value", [("COMFORT", 0), ("ECONOMY", 1), ("AWAY", 2)])
def test_set_hot_water_mode(requests_mock, mode, value):
    heat_pump, register_write = setup_heat_pump(requests_mock, "iTec_XTR.txt")

    heat_pump.set_hot_water_mode(mode)

    assert register_write.called_once
    body = register_write.last_request.json()
    assert body["registerSpecificationId"] == HOT_WATER_MODE_REGISTER_ID
    assert body["registerValue"] == value


def test_hot_water_mode_on_calibra(requests_mock):
    heat_pump, register_write = setup_heat_pump(
        requests_mock,
        "ncp_1033.txt",
        extra_registers=[CALIBRA_HOT_WATER_MODE_REGISTER],
    )

    assert heat_pump.hot_water_mode == "NORMAL"
    assert heat_pump.available_hot_water_modes == ["ECONOMY", "NORMAL", "COMFORT"]

    heat_pump.set_hot_water_mode("COMFORT")

    assert register_write.called_once
    body = register_write.last_request.json()
    assert body["registerSpecificationId"] == 115709
    assert body["registerValue"] == 5


def test_hot_water_mode_is_kept_when_both_registers_exist(requests_mock):
    heat_pump, _ = setup_heat_pump(
        requests_mock,
        "iTec_XTR.txt",
        extra_registers=[CALIBRA_HOT_WATER_MODE_REGISTER],
    )

    assert heat_pump.hot_water_mode == "COMFORT"
    assert heat_pump.available_hot_water_modes == ["COMFORT", "ECONOMY", "AWAY"]


def test_failed_write_keeps_the_previous_hot_water_mode(requests_mock):
    heat_pump, _ = setup_heat_pump(requests_mock, "iTec_XTR.txt", 400)

    with pytest.raises(NetworkException):
        heat_pump.set_hot_water_mode("AWAY")

    assert heat_pump.hot_water_mode == "COMFORT"


def test_unknown_hot_water_mode_is_not_sent(requests_mock):
    heat_pump, register_write = setup_heat_pump(requests_mock, "iTec_XTR.txt")

    heat_pump.set_hot_water_mode("OFF")

    assert not register_write.called


@pytest.mark.parametrize("test_data_file", ["iTec_IQ.txt", "ncp_1033.txt"])
def test_heat_pump_without_hot_water_mode(requests_mock, test_data_file):
    heat_pump, register_write = setup_heat_pump(requests_mock, test_data_file)

    heat_pump.set_hot_water_mode("COMFORT")

    assert heat_pump.hot_water_mode is None
    assert heat_pump.available_hot_water_modes == []
    assert not register_write.called
