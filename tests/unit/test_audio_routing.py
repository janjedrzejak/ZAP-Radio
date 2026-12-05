from unittest.mock import Mock, call

from zap_radio.audio.routing import (
    OutputBackend,
    OutputConfiguration,
    OutputDevice,
    OutputRouteError,
    OutputRouter,
    OutputState,
    OutputStorageError,
)

USB = OutputDevice(b"usb\x00endpoint", "Speakers")
BUILT_IN = OutputDevice(b"internal", "Speakers")


def make_router(selected=None):
    backend = Mock(spec=OutputBackend)
    backend.outputs.return_value = (USB, BUILT_IN)
    configuration = Mock(spec=OutputConfiguration)
    configuration.read.return_value = selected
    router = OutputRouter(backend, configuration)
    return router, backend, configuration


def test_available_devices_do_not_choose_a_default():
    router, backend, configuration = make_router()

    assert router.state is OutputState.UNSELECTED
    assert router.devices == (USB, BUILT_IN)
    assert backend.method_calls == [call.outputs()]
    configuration.save.assert_not_called()


def test_select_persists_exact_id_even_when_descriptions_match():
    router, backend, configuration = make_router()
    router.select(BUILT_IN.identifier)

    assert router.selected_id == BUILT_IN.identifier
    assert router.state is OutputState.READY
    configuration.save.assert_called_once_with(BUILT_IN.identifier)
    backend.bind_muted.assert_called_once_with(BUILT_IN.identifier)


def test_default_change_keeps_route_when_selected_endpoint_remains_available():
    router, backend, _ = make_router(USB.identifier)
    backend.reset_mock()
    backend.outputs.return_value = (BUILT_IN, USB)

    router.refresh()

    assert router.state is OutputState.READY
    assert backend.method_calls == [call.outputs()]


def test_removal_detaches_and_return_binds_only_same_endpoint_muted():
    router, backend, configuration = make_router(USB.identifier)
    backend.reset_mock()
    backend.outputs.return_value = (BUILT_IN,)

    router.refresh()

    assert router.state is OutputState.MISSING
    assert router.selected_id == USB.identifier
    assert backend.method_calls == [call.outputs(), call.silence_and_detach()]
    backend.outputs.return_value = (BUILT_IN, USB)
    router.refresh()

    assert router.state is OutputState.READY
    backend.bind_muted.assert_called_once_with(USB.identifier)
    configuration.save.assert_not_called()


def test_stale_selection_does_not_replace_saved_device():
    router, backend, configuration = make_router(USB.identifier)
    backend.outputs.return_value = (USB,)

    router.select(BUILT_IN.identifier)

    assert router.state is OutputState.READY
    assert router.selected_id == USB.identifier
    backend.silence_and_detach.assert_not_called()
    configuration.save.assert_not_called()


def test_failed_save_keeps_route_detached_until_deliberate_retry():
    router, backend, configuration = make_router(USB.identifier)
    configuration.save.side_effect = OutputStorageError
    backend.reset_mock()
    router.select(BUILT_IN.identifier)
    router.refresh()

    assert router.state is OutputState.STORAGE_ERROR
    assert router.selected_id == USB.identifier
    backend.silence_and_detach.assert_called_once()
    backend.bind_muted.assert_not_called()

    configuration.save.side_effect = None
    router.select(BUILT_IN.identifier)
    backend.bind_muted.assert_called_once_with(BUILT_IN.identifier)
    assert router.state is OutputState.READY


def test_binding_failure_does_not_fall_back():
    router, backend, _ = make_router()
    backend.bind_muted.side_effect = OutputRouteError

    router.select(USB.identifier)

    assert router.state is OutputState.ROUTE_ERROR
    backend.bind_muted.assert_called_once_with(USB.identifier)


def test_inventory_failure_stops_active_route():
    router, backend, _ = make_router(USB.identifier)
    backend.outputs.side_effect = OutputRouteError
    router.refresh()
    assert router.state is OutputState.ROUTE_ERROR
    backend.silence_and_detach.assert_called_once()
