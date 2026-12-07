"""Cover entities: trunk, frunk, charge port door and windows."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .binary_sensor import _any, _closure, _window_attributes
from .closures import (
    frunk_close_available,
    frunk_stop_available,
    is_cybertruck,
    powered_frunk,
    trunk_close_available,
)
from .const import TeslaBLEConfigEntry
from .entity import TeslaBLEEntity, async_add_supported_entities
from .manager import TeslaBLEManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TeslaBLEConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    manager: TeslaBLEManager = entry.runtime_data
    if not manager.can_control_vehicle:
        return
    async_add_entities(
        [
            TeslaTrunkCover(manager),
            TeslaFrunkCover(manager),
            TeslaChargePortCover(manager),
            TeslaWindowsCover(manager),
        ]
    )
    vault = TeslaTonneauCover(manager)
    if is_cybertruck(manager.vin):
        async_add_entities([vault])
    else:
        async_add_supported_entities(
            manager,
            async_add_entities,
            [(vault, ("tonneau_percent_open", "tonneau_state", "tonneau_in_motion"))],
        )
    async_add_supported_entities(
        manager, async_add_entities, [(TeslaSunroofCover(manager), ("sun_roof_percent_open",))]
    )


class TeslaTrunkCover(TeslaBLEEntity, CoverEntity):
    _attr_translation_key = "trunk"
    _attr_device_class = CoverDeviceClass.DOOR

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_trunk", "vehicle_status")

    @property
    def supported_features(self) -> CoverEntityFeature:
        features = CoverEntityFeature.OPEN
        if trunk_close_available(self.manager.vin):
            features |= CoverEntityFeature.CLOSE
        return features

    @property
    def is_closed(self) -> bool | None:
        value = _closure(self.manager, "rear_trunk")
        return None if value is None else not value

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_open_trunk()

    async def async_close_cover(self, **kwargs) -> None:
        if not trunk_close_available(self.manager.vin):
            raise HomeAssistantError("This tailgate closes by hand")
        await self.manager.async_close_trunk()


class TeslaFrunkCover(TeslaBLEEntity, CoverEntity):
    _attr_translation_key = "frunk"
    _attr_device_class = CoverDeviceClass.DOOR

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_frunk", "vehicle_status")

    def _raw(self) -> int | None:
        raw = self.manager.vehicle_status.get("closures_raw", {}).get("front_trunk")
        return raw if isinstance(raw, int) else None

    @property
    def supported_features(self) -> CoverEntityFeature:
        features = CoverEntityFeature.OPEN
        raw = self._raw()
        powered = powered_frunk(self.manager.vin, raw, seen_motion=self.manager._powered_frunk_seen)
        if frunk_close_available(powered, raw):
            features |= CoverEntityFeature.CLOSE
        if frunk_stop_available(powered, raw):
            features |= CoverEntityFeature.STOP
        return features

    @property
    def is_closed(self) -> bool | None:
        value = _closure(self.manager, "front_trunk")
        return None if value is None else not value

    @property
    def is_opening(self) -> bool | None:
        raw = self._raw()
        return None if raw is None else raw == 5

    @property
    def is_closing(self) -> bool | None:
        raw = self._raw()
        return None if raw is None else raw == 6

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_open_frunk()

    async def async_close_cover(self, **kwargs) -> None:
        await self.manager.async_close_frunk()

    async def async_stop_cover(self, **kwargs) -> None:
        await self.manager.async_stop_frunk()


class TeslaTonneauCover(TeslaBLEEntity, CoverEntity):
    """Cybertruck bed cover. Separate from the tailgate, which is the trunk cover."""

    _attr_translation_key = "tonneau"
    _attr_device_class = CoverDeviceClass.DOOR
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_tonneau", "vehicle_status")

    def _bounded(self, value: Any) -> int | None:
        return value if isinstance(value, int) and 0 <= value <= 100 else None

    def _percent(self) -> int | None:
        if self.manager.closure_motion("tonneau") in (5, 6):
            return None
        value = self.manager.preferred_closure_value(
            self._bounded(self.manager.vehicle_status.get("tonneau_percent_open")),
            self._bounded(self.manager.closures_state.get("tonneau_percent_open")),
        )
        return value if isinstance(value, int) else None

    def _raw(self) -> int | None:
        motion = self.manager.closure_motion("tonneau")
        if motion is not None:
            return motion
        vcsec = self.manager.vehicle_status.get("closures_raw", {}).get("tonneau")
        car = self.manager.closures_state.get("tonneau_state")
        value = self.manager.preferred_closure_value(
            vcsec if isinstance(vcsec, int) else None,
            car if isinstance(car, int) else None,
        )
        return value if isinstance(value, int) else None

    @property
    def current_cover_position(self) -> int | None:
        return self._percent()

    @property
    def is_closed(self) -> bool | None:
        if self.manager.closure_motion("tonneau") in (5, 6):
            return False
        percent = self._percent()
        if percent is not None:
            return percent == 0
        raw = self._raw()
        if raw is None:
            return None
        return raw == 0

    @property
    def is_opening(self) -> bool | None:
        raw = self._raw()
        return None if raw is None else raw == 5

    @property
    def is_closing(self) -> bool | None:
        raw = self._raw()
        return None if raw is None else raw == 6

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_open_tonneau()

    async def async_close_cover(self, **kwargs) -> None:
        await self.manager.async_close_tonneau()

    async def async_stop_cover(self, **kwargs) -> None:
        await self.manager.async_stop_tonneau()


class TeslaChargePortCover(TeslaBLEEntity, CoverEntity):
    _attr_translation_key = "charge_port"
    _attr_device_class = CoverDeviceClass.DOOR
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_charge_port", "charge_state")

    @property
    def is_closed(self) -> bool | None:
        open_door = self.manager.charge_state.get("charge_port_door_open")
        if open_door is not None:
            return not open_door
        return None

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_open_charge_port()

    async def async_close_cover(self, **kwargs) -> None:
        await self.manager.async_close_charge_port()


class TeslaWindowsCover(TeslaBLEEntity, CoverEntity):
    _attr_translation_key = "windows"
    _attr_device_class = CoverDeviceClass.WINDOW
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_windows", "closures_state")

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attrs = dict(super().extra_state_attributes or {})
        attrs.update(_window_attributes(self.manager) or {})
        return attrs or None

    @property
    def is_closed(self) -> bool | None:
        values = [
            self.manager.closures_state.get(key)
            for key in (
                "window_open_driver_front",
                "window_open_passenger_front",
                "window_open_driver_rear",
                "window_open_passenger_rear",
            )
        ]
        opened = _any(values)
        return None if opened is None else not opened

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_vent_windows()

    async def async_close_cover(self, **kwargs) -> None:
        await self.manager.async_close_windows()


class TeslaSunroofCover(TeslaBLEEntity, CoverEntity):
    _attr_translation_key = "sunroof"
    _attr_icon = "mdi:car-select"
    _attr_device_class = CoverDeviceClass.WINDOW
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.SET_POSITION

    def __init__(self, manager: TeslaBLEManager) -> None:
        super().__init__(manager, "cover_sunroof", "closures_state")

    @property
    def current_cover_position(self) -> int | None:
        value = self.manager.closures_state.get("sun_roof_percent_open")
        return value if isinstance(value, int) and 0 <= value <= 100 else None

    @property
    def is_closed(self) -> bool | None:
        position = self.current_cover_position
        return None if position is None else position == 0

    async def async_open_cover(self, **kwargs) -> None:
        await self.manager.async_set_sunroof_position(100)

    async def async_close_cover(self, **kwargs) -> None:
        await self.manager.async_set_sunroof_position(0)

    async def async_set_cover_position(self, **kwargs) -> None:
        await self.manager.async_set_sunroof_position(kwargs["position"])
