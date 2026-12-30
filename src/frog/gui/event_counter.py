"""Provides a class for monitoring events such as device opening/closing."""

from collections.abc import Callable, Sequence
from typing import Any

from pubsub import pub

from frog.device_info import DeviceInstanceRef


class EventCounter:
    """A class for monitoring events such as device opening/closing.

    Callbacks are run when the desired count is reached and when the count drops below
    the target.
    """

    def __init__(
        self,
        on_target_reached: Callable[[], Any],
        on_below_target: Callable[[], Any],
        target_count: int | None = None,
        device_names: Sequence[str] = (),
    ) -> None:
        """Create a new EventCounter.

        Args:
            on_target_reached: Callback for when target_count is reached
            on_below_target: Callback for when count drops below target_count
            target_count: The target count on which on_target_reached will be run
            device_names: The names of serial device topics to subscribe to
        """
        if target_count is None:
            if not device_names:
                raise ValueError("Must supply either target_count or device_names")
            target_count = len(device_names)

        self._count = 0
        self._target_count = target_count
        self._on_target_reached = on_target_reached
        self._on_below_target = on_below_target

        self._open_devices: set[str] = set()
        """The names of the devices which are currently open."""

        # Subscribe to devices' open/close messages
        for name in device_names:
            pub.subscribe(self._on_device_opened, f"device.opened.{name}")
            pub.subscribe(self._on_device_closed, f"device.closed.{name}")

    def increment(self) -> None:
        """Increase the counter by one and run callback if target reached."""
        self._count += 1
        if self._count == self._target_count:
            self._on_target_reached()

    def decrement(self) -> None:
        """Decrease the counter by one and run callback if count drops below target."""
        self._count -= 1
        if self._count == self._target_count - 1:
            self._on_below_target()

    def _on_device_opened(self, topic: Any = pub.AUTO_TOPIC) -> None:
        """Increase the counter on device open.

        Args:
            topic: The message's topic (supplied by pubsub)
        """
        name = topic.getName().removeprefix("device.opened.")
        if name not in self._open_devices:
            self._open_devices.add(name)
            self.increment()

    def _on_device_closed(self, instance: DeviceInstanceRef) -> None:
        """Decrease the counter on device close.

        Closed messages are also sent for devices which failed to open. These must be
        ignored or the count will be too low when the device is opened successfully.
        """
        name = str(instance)
        if name in self._open_devices:
            self._open_devices.remove(name)
            self.decrement()
