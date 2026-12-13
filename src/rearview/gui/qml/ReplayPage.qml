// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    id: page
    signal openClip(string path)
    signal showAllClips()

    readonly property bool recording: backend.recorderState === "recording"
    readonly property bool paused: backend.recorderState === "paused"

    header: PageHeader {
        title: qsTr("Replay")

        Rectangle {
            implicitWidth: 10
            implicitHeight: 10
            radius: 5
            color: page.recording ? "#da4453"
                 : backend.recorderState === "error" ? "#f67400" : page.palette.mid
        }
        Label { text: backend.statusText }
        Button {
            text: page.paused ? qsTr("Resume") : qsTr("Pause")
            icon.name: page.paused ? "media-playback-start" : "media-playback-pause"
            enabled: page.recording || page.paused
            onClicked: backend.togglePause()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        SectionHeading {
            Layout.fillWidth: true
            text: qsTr("Replay buffer")
            note: backend.bufferSummary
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
                Label { text: backend.bufferLabel; opacity: 0.65 }
                Item { Layout.fillWidth: true }
                Label { text: qsTr("now"); opacity: 0.65 }
            }
        }

        Label {
            Layout.fillWidth: true
            visible: backend.errorText.length > 0
            text: backend.errorText
            color: "#da4453"
            wrapMode: Text.Wrap
        }
        Label {
            Layout.fillWidth: true
            visible: page.paused
            text: qsTr("The buffer is paused, so there is nothing to save. Resume to keep recording.")
            wrapMode: Text.Wrap
            opacity: 0.8
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            columns: 3
            columnSpacing: 12
            rowSpacing: 4

            Repeater {
                model: [
                    { label: qsTr("Save last 30 s"), length: "30", key: backend.config.hotkeys.save_30 },
                    { label: qsTr("Save last 1 min"), length: "60", key: backend.config.hotkeys.save_60 },
                    { label: qsTr("Save whole buffer"), length: "full", key: backend.config.hotkeys.save_full }
                ]
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 4

                    Button {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 44
                        text: modelData.label
                        icon.name: "document-save"
                        highlighted: modelData.length === "60"
                        enabled: page.recording
                        onClicked: backend.save(modelData.length)
                    }
                    Label {
                        Layout.alignment: Qt.AlignHCenter
                        text: backend.keyLabel(modelData.key)
                        opacity: 0.55
                    }
                }
            }
        }

        SectionHeading {
            Layout.fillWidth: true
            Layout.topMargin: 16
            text: qsTr("Recent clips")

            ToolButton {
                visible: backend.recentClips.length > 0
                text: qsTr("Show all")
                icon.name: "go-next"
                onClicked: page.showAllClips()
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            GridLayout {
                anchors.left: parent.left
                anchors.right: parent.right
                columns: 4
                columnSpacing: 8
                visible: backend.recentClips.length > 0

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

            Placeholder {
                anchors.centerIn: parent
                width: Math.min(parent.width - 40, 420)
                visible: backend.recentClips.length === 0
                iconName: "folder-videos"
                text: qsTr("No clips yet")
                explanation: qsTr("Press %1 while you play to save the last 30 seconds.")
                             .arg(backend.keyLabel(backend.config.hotkeys.save_30))
            }
        }
    }
}
