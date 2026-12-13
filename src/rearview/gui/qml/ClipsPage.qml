// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtMultimedia

Page {
    id: page

    readonly property var clip: list.currentIndex >= 0 && list.currentIndex < backend.clips.length ? backend.clips[list.currentIndex] : null

    function selectPath(path) {
        for (let i = 0; i < backend.clips.length; ++i) {
            if (backend.clips[i].path === path) {
                list.currentIndex = i;
                return;
            }
        }
    }

    readonly property int sizeMb: sizeGroup.checkedButton ? sizeGroup.checkedButton.mb : 0

    Loader {
        id: shareDialog
        source: "ShareDialog.qml"
    }

    Connections {
        target: backend
        function onShareReady(url) {
            shareDialog.item.openFor(url);
        }
    }

    function formatTime(ms) {
        const s = Math.floor(ms / 1000);
        return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    }

    header: PageHeader {
        title: qsTr("Clips")

        Button {
            text: qsTr("Open folder")
            icon.name: "folder-open"
            onClicked: backend.openFolder()
        }
    }

    SplitView {
        anchors.fill: parent

        ListView {
            id: list
            SplitView.preferredWidth: 280
            SplitView.minimumWidth: 200
            // With no clips the detail pane says so; an empty column is noise.
            visible: count > 0
            clip: true
            currentIndex: -1
            model: backend.clips
            ScrollBar.vertical: ScrollBar {}

            delegate: ItemDelegate {
                required property var modelData
                required property int index
                width: ListView.view.width
                highlighted: ListView.isCurrentItem
                onClicked: list.currentIndex = index

                contentItem: ColumnLayout {
                    spacing: 2
                    Label {
                        visible: index === 0 || backend.clips[index - 1].group !== modelData.group
                        text: modelData.group
                        font.weight: Font.DemiBold
                        opacity: 0.7
                        bottomPadding: 4
                    }
                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        elide: Text.ElideMiddle
                    }
                    Label {
                        text: modelData.when + " · " + modelData.sizeMb + " MB"
                        opacity: 0.7
                    }
                }
            }

        }

        Item {
            SplitView.fillWidth: true

            Placeholder {
                anchors.centerIn: parent
                width: Math.min(parent.width - 40, 420)
                visible: page.clip === null
                iconName: list.count > 0 ? "video-x-generic" : "folder-videos"
                text: list.count > 0 ? qsTr("Select a clip") : qsTr("No clips yet")
                explanation: list.count > 0 ? qsTr("Preview it here, then copy or share it.")
                                            : qsTr("Press %1 while you play to save the last 30 seconds.")
                                              .arg(backend.keyLabel(backend.config.hotkeys.save_30))
            }

            ScrollView {
                id: detailScroll
                anchors.fill: parent
                visible: page.clip !== null
                contentWidth: availableWidth

                ColumnLayout {
                    width: detailScroll.availableWidth
                    spacing: 12

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.margins: 20
                        spacing: 12

                        RowLayout {
                            Layout.fillWidth: true
                            Label {
                                Layout.fillWidth: true
                                text: page.clip ? page.clip.name : ""
                                font.pointSize: Math.round(Qt.application.font.pointSize * 1.2)
                                font.weight: Font.DemiBold
                                elide: Text.ElideMiddle
                            }
                            ToolButton {
                                icon.name: "document-open-folder"
                                text: qsTr("Show in folder")
                                display: AbstractButton.IconOnly
                                ToolTip.visible: hovered
                                ToolTip.text: text
                                onClicked: backend.showInFolder(page.clip.path)
                            }
                            ToolButton {
                                icon.name: "edit-delete"
                                text: qsTr("Move to trash")
                                display: AbstractButton.IconOnly
                                ToolTip.visible: hovered
                                ToolTip.text: text
                                onClicked: {
                                    player.stop();
                                    backend.trashClip(page.clip.path);
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.min(width * 9 / 16, 360)
                            color: "black"
                            radius: 4

                            MediaPlayer {
                                id: player
                                source: page.clip ? page.clip.url : ""
                                videoOutput: video
                                audioOutput: AudioOutput {}
                            }
                            VideoOutput {
                                id: video
                                anchors.fill: parent
                            }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: player.playing ? player.pause() : player.play()
                            }
                            RoundButton {
                                anchors.centerIn: parent
                                visible: !player.playing
                                icon.name: "media-playback-start"
                                text: qsTr("Play")
                                display: AbstractButton.IconOnly
                                onClicked: player.play()
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            ToolButton {
                                icon.name: player.playing ? "media-playback-pause" : "media-playback-start"
                                text: player.playing ? qsTr("Pause") : qsTr("Play")
                                display: AbstractButton.IconOnly
                                onClicked: player.playing ? player.pause() : player.play()
                            }
                            Slider {
                                Layout.fillWidth: true
                                from: 0
                                to: Math.max(1, player.duration)
                                value: player.position
                                onMoved: player.position = value
                            }
                            Label {
                                text: page.formatTime(player.position) + " / " + page.formatTime(player.duration)
                                font.family: "monospace"
                            }
                        }

                        SectionHeading {
                            Layout.fillWidth: true
                            Layout.topMargin: 8
                            text: qsTr("Share")
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            RowLayout {
                                Label {
                                    text: qsTr("Size:")
                                }
                                ButtonGroup {
                                    id: sizeGroup
                                }
                                Repeater {
                                    model: [
                                        {
                                            label: qsTr("Original"),
                                            mb: 0
                                        },
                                        {
                                            label: qsTr("50 MB"),
                                            mb: 50
                                        },
                                        {
                                            label: qsTr("20 MB"),
                                            mb: 20
                                        }
                                    ]
                                    delegate: RadioButton {
                                        required property var modelData
                                        readonly property int mb: modelData.mb
                                        text: modelData.label
                                        ButtonGroup.group: sizeGroup
                                        checked: modelData.mb === backend.config.share.default_target_mb
                                    }
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: 0.7
                                text: qsTr("Nothing is sent for you: paste into Discord and press Enter yourself. " + "With a size chosen, big or non-H.264 clips are re-encoded first.")
                            }

                            RowLayout {
                                visible: backend.busy
                                BusyIndicator {
                                    running: backend.busy
                                    implicitWidth: 28
                                    implicitHeight: 28
                                }
                                Label {
                                    text: backend.busyText
                                }
                            }

                            Flow {
                                Layout.fillWidth: true
                                spacing: 8

                                Button {
                                    text: qsTr("Copy and open Discord")
                                    icon.name: "document-send"
                                    highlighted: true
                                    enabled: !backend.busy
                                    onClicked: backend.copyAndOpenDiscord(page.clip.path, page.sizeMb)
                                }
                                Button {
                                    text: qsTr("Copy file")
                                    icon.name: "edit-copy"
                                    enabled: !backend.busy
                                    onClicked: backend.copyFile(page.clip.path, page.sizeMb)
                                }
                                Button {
                                    text: qsTr("Open with…")
                                    icon.name: "document-open"
                                    enabled: !backend.busy
                                    onClicked: backend.openWith(page.clip.path, page.sizeMb)
                                }
                                Button {
                                    // Only where KDE's Purpose framework is installed.
                                    visible: shareDialog.status === Loader.Ready
                                    text: qsTr("Share…")
                                    icon.name: "document-share"
                                    enabled: !backend.busy
                                    onClicked: backend.shareWith(page.clip.path, page.sizeMb)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
