from contextlib import nullcontext

from PySide6.QtCore import QMetaObject, QPointF, Qt, QTimer
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from zap_radio.main import load_shell, run_instance


def named(window, name):
    item = window.findChild(QQuickItem, name)
    assert item is not None, name
    return item


def click(window, name):
    item = named(window, name)
    assert item.isVisible() and item.isEnabled(), name
    assert QMetaObject.invokeMethod(item, "clicked")


def test_tutorial_offers_once_guides_controls_and_can_be_reopened(
    qapp, qtbot, tmp_path, monkeypatch
):
    monkeypatch.setattr("zap_radio.main.hold_installation_mutex", nullcontext)
    profile = tmp_path / "profile"

    def launch(expected_offer, inspect):
        observations = []

        def capture(controller, recovery, desktop, *, offer_tutorial):
            engine = load_shell(controller, recovery, desktop, offer_tutorial=offer_tutorial)
            (window,) = engine.rootObjects()
            window.setWidth(840)
            window.setHeight(440)

            def observe():
                try:
                    card = named(window, "tutorialCard")
                    assert card.isVisible() == expected_offer == offer_tutorial
                    assert window.property("currentPage") == 0
                    inspect(window, card, controller)
                    observations.append(None)
                except Exception as error:
                    observations.append(error)
                finally:
                    qapp.quit()

            QTimer.singleShot(0, observe)
            return engine

        monkeypatch.setattr("zap_radio.main.load_shell", capture)
        assert run_instance(qapp, profile) == 0
        assert len(observations) == 1
        if observations[0] is not None:
            raise observations[0]

    def first(window, card, controller):
        click(window, "tutorialExit")
        assert not card.isVisible()
        click(window, "openTutorialButton")
        qapp.processEvents()
        assert card.isVisible()
        assert window.activeFocusItem() == named(window, "tutorialNext")

        highlight = named(window, "tutorialHighlight")
        page_scroll = named(window, "mainPageScroll")

        def target(page, name):
            def on_screen():
                assert window.property("currentPage") == page
                assert highlight.isVisible()
                assert card.property("activeTarget").objectName() == name
                top = page_scroll.mapToScene(QPointF()).y()
                bottom = top + page_scroll.height()
                marker_top = highlight.mapToScene(QPointF()).y()
                marker_bottom = marker_top + highlight.height()
                assert marker_top < bottom and marker_bottom > top

            qtbot.waitUntil(on_screen)

        target(3, "audioOutputPicker")
        window.setProperty("currentPage", 4)
        assert not highlight.isVisible()
        click(window, "tutorialShowStep")
        target(3, "audioOutputPicker")
        for page, name in (
            (3, "audioOutputStatus"),
            (2, "libraryImportActions"),
            (2, "newPlaylistName"),
            (1, "addScheduleSlot"),
            (3, "masterMute"),
            (3, "calibrationControls"),
            (0, "commissioningManualTest"),
        ):
            click(window, "tutorialNext")
            target(page, name)
        click(window, "tutorialBack")
        target(3, "calibrationControls")
        click(window, "tutorialNext")
        target(0, "commissioningManualTest")

        stop = named(window, "emergencyStopButton")
        assert card.mapToScene(QPointF()).y() > stop.mapToScene(QPointF(0, stop.height())).y()
        assert controller.operatorAudio.mode == ""
        stop_center = stop.mapToScene(QPointF(stop.width() / 2, stop.height() / 2))
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=stop_center.toPoint())
        assert controller.stopSaved
        target(0, "releaseStopButton")
        click(window, "tutorialNext")
        target(0, "commissioningInstruction")
        assert not named(window, "enableAutomation").isEnabled()
        click(window, "tutorialNext")
        assert not card.isVisible()
        assert controller.stopSaved and not controller.automationAllowed

    def second(window, card, controller):
        assert controller.stopSaved
        click(window, "openTutorialButton")
        qapp.processEvents()
        assert card.isVisible()
        QTest.keyClick(window, Qt.Key.Key_Escape)
        assert not card.isVisible()
        assert controller.stopSaved

    launch(True, first)
    launch(False, second)
