// SPDX-License-Identifier: GPL-3.0-or-later
// Plain Qt Quick Controls: with the distribution's Qt on Plasma they use the
// Breeze (org.kde.desktop) style automatically, elsewhere the system default.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    width: 1040
    height: 720
    minimumWidth: 760
    minimumHeight: 520
    visible: false
    title: "Rearview"

    onClosing: function (close) {
        if (backend.trayAvailable) {
            close.accepted = false
            window.hide()
        }
    }

    Connections {
        target: backend
        function onShowClipRequested(path) {
            pages.currentIndex = 1
            clipsPage.selectPath(path)
        }
        function onMessage(kind, text) {
            banner.show(kind, text)
        }
        function onClipTrashed(name) {
            banner.show("info", qsTr("Moved %1 to the trash.").arg(name), qsTr("Undo"))
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Pane {
            Layout.fillHeight: true
            Layout.preferredWidth: 184
            padding: 8

            ColumnLayout {
                anchors.fill: parent
                spacing: 4

                Repeater {
                    model: [
                        { label: qsTr("Replay"), icon: "media-playlist-repeat" },
                        { label: qsTr("Clips"), icon: "folder-videos" },
                        { label: qsTr("Settings"), icon: "configure" }
                    ]
                    delegate: ItemDelegate {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        topPadding: 9
                        bottomPadding: 9
                        leftPadding: 12
                        text: modelData.label
                        icon.name: modelData.icon
                        highlighted: pages.currentIndex === index
                        onClicked: pages.currentIndex = index
                    }
                }

                Item { Layout.fillHeight: true }
            }
        }

        Rectangle {
            Layout.fillHeight: true
            implicitWidth: 1
            color: window.palette.mid
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            MessageBanner {
                id: banner
                onActionTriggered: backend.undoTrash()
                Layout.fillWidth: true
            }

            StackLayout {
                id: pages
                Layout.fillWidth: true
                Layout.fillHeight: true

                ReplayPage {
                    onShowAllClips: pages.currentIndex = 1
                    onOpenClip: function (path) {
                        pages.currentIndex = 1
                        clipsPage.selectPath(path)
                    }
                }
                ClipsPage { id: clipsPage }
                SettingsPage {}
            }
        }
    }
}
