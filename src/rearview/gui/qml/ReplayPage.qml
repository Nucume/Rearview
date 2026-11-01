// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    id: page
    signal openClip(string path)

    readonly property bool recording: backend.recorderState === "recording"

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 8
            spacing: 10

            Label {
                text: qsTr("Replay")
                font.pixelSize: 20
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            Rectangle {
                implicitWidth: 10
                implicitHeight: 10
                radius: 5
                color: page.recording ? "#da4453"
                     : backend.recorderState === "error" ? "#f67400" : page.palette.mid
            }
            Label { text: backend.statusText }
            Button {
                text: backend.recorderState === "paused" ? qsTr("Resume") : qsTr("Pause")
                icon.name: backend.recorderState === "paused" ? "media-playback-start"
                                                              : "media-playback-pause"
                enabled: page.recording || backend.recorderState === "paused"
                onClicked: backend.togglePause()
            }
        }
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        // No contentWidth: availableWidth here. As the Page's only content it
        // feeds the Page's implicitWidth and makes a binding loop.
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        ColumnLayout {
            width: scroll.availableWidth
            spacing: 16

            Item { implicitHeight: 4 }

            GroupBox {
                title: qsTr("Replay buffer")
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    Label {
                        text: backend.bufferSummary
                        opacity: 0.75
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        ProgressBar {
                            Layout.fillWidth: true
                            from: 0
                            to: 1
                            value: backend.bufferFill
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Label { text: backend.bufferLabel; opacity: 0.7; font.family: "monospace" }
                            Item { Layout.fillWidth: true }
                            Label { text: qsTr("now"); opacity: 0.7; font.family: "monospace" }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        visible: backend.errorText.length > 0
                        text: backend.errorText
                        color: "#da4453"
                        wrapMode: Text.Wrap
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        columnSpacing: 12

                        Repeater {
                            model: [
                                { label: qsTr("Save last 30 s"), length: "30", key: backend.config.hotkeys.save_30 },
                                { label: qsTr("Save last 1 min"), length: "60", key: backend.config.hotkeys.save_60 },
                                { label: qsTr("Save whole buffer"), length: "full", key: backend.config.hotkeys.save_full }
                            ]
                            delegate: Button {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: 48
                                text: modelData.label
                                icon.name: "document-save"
                                highlighted: modelData.length === "60"
                                enabled: page.recording
                                onClicked: backend.save(modelData.length)
                                ToolTip.visible: hovered
                                ToolTip.delay: 600
                                ToolTip.text: qsTr("Suggested shortcut: %1").arg(modelData.key)
                            }
                        }
                    }
                }
            }

            GroupBox {
                title: qsTr("Recent clips")
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                Layout.bottomMargin: 16

                ColumnLayout {
                    anchors.fill: parent

                    Label {
                        visible: backend.recentClips.length === 0
                        text: qsTr("No clips yet. Press a save shortcut while you play.")
                        opacity: 0.7
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 8

                        Repeater {
                            model: backend.recentClips
                            delegate: ItemDelegate {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                onClicked: page.openClip(modelData.path)
                                contentItem: ColumnLayout {
                                    spacing: 2
                                    Label {
                                        Layout.fillWidth: true
                                        text: modelData.name
                                        elide: Text.ElideMiddle
                                        font.weight: Font.Medium
                                    }
                                    Label {
                                        text: modelData.group + " " + modelData.when + " · " + modelData.sizeMb + " MB"
                                        opacity: 0.7
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
