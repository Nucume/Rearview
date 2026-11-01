// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Page {
    id: page
    readonly property var cfg: backend.config

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            Label {
                text: qsTr("Settings")
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        TabBar {
            id: tabs
            Layout.fillWidth: true
            TabButton { text: qsTr("Capture") }
            TabButton { text: qsTr("Shortcuts") }
            TabButton { text: qsTr("Discord") }
        }

        StackLayout {
            currentIndex: tabs.currentIndex
            Layout.fillWidth: true
            Layout.fillHeight: true

            // -- Capture ------------------------------------------------
            ScrollView {
                id: captureScroll
                contentWidth: availableWidth

                GridLayout {
                    width: Math.min(captureScroll.availableWidth - 48, 680)
                    x: 24
                    y: 24
                    columns: 2
                    columnSpacing: 16
                    rowSpacing: 12

                    Label { text: qsTr("Source:"); Layout.alignment: Qt.AlignRight }
                    ComboBox {
                        Layout.preferredWidth: 300
                        textRole: "text"
                        valueRole: "value"
                        model: [
                            { value: "screen", text: qsTr("Whole screen (fastest)") },
                            { value: "portal", text: qsTr("Ask with the desktop portal") }
                        ]
                        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(page.cfg.capture.source))
                        onActivated: backend.setSetting("capture", "source", currentValue)
                    }

                    Label { text: qsTr("Buffer length:"); Layout.alignment: Qt.AlignRight }
                    SpinBox {
                        from: 30
                        to: 1800
                        stepSize: 30
                        value: page.cfg.capture.buffer_seconds
                        textFromValue: function (v) {
                            return v % 60 === 0 ? (v / 60) + " min" : Math.floor(v / 60) + " min " + (v % 60) + " s"
                        }
                        onValueModified: backend.setSetting("capture", "buffer_seconds", value)
                    }

                    Label { text: qsTr("Frame rate:"); Layout.alignment: Qt.AlignRight }
                    SpinBox {
                        from: 15
                        to: 240
                        stepSize: 5
                        value: page.cfg.capture.fps
                        textFromValue: function (v) { return v + " fps" }
                        onValueModified: backend.setSetting("capture", "fps", value)
                    }

                    Label { text: qsTr("Quality:"); Layout.alignment: Qt.AlignRight }
                    ComboBox {
                        Layout.preferredWidth: 300
                        textRole: "text"
                        valueRole: "value"
                        model: [
                            { value: "medium", text: qsTr("Medium") },
                            { value: "high", text: qsTr("High") },
                            { value: "very_high", text: qsTr("Very high") },
                            { value: "ultra", text: qsTr("Ultra") }
                        ]
                        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(page.cfg.capture.quality))
                        onActivated: backend.setSetting("capture", "quality", currentValue)
                    }

                    Label { text: qsTr("Codec:"); Layout.alignment: Qt.AlignRight }
                    ComboBox {
                        Layout.preferredWidth: 300
                        textRole: "text"
                        valueRole: "value"
                        model: [
                            { value: "auto", text: qsTr("Automatic (H.264)") },
                            { value: "h264", text: "H.264" },
                            { value: "hevc", text: "HEVC" },
                            { value: "av1", text: "AV1" }
                        ]
                        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(page.cfg.capture.codec))
                        onActivated: backend.setSetting("capture", "codec", currentValue)
                    }

                    Label { text: qsTr("Audio:"); Layout.alignment: Qt.AlignRight | Qt.AlignTop; topPadding: 6 }
                    ColumnLayout {
                        CheckBox {
                            text: qsTr("Game and desktop audio")
                            checked: page.cfg.capture.game_audio
                            onToggled: backend.setSetting("capture", "game_audio", checked)
                        }
                        CheckBox {
                            text: qsTr("Microphone")
                            checked: page.cfg.capture.microphone
                            onToggled: backend.setSetting("capture", "microphone", checked)
                        }
                    }

                    Label { text: qsTr("Save clips to:"); Layout.alignment: Qt.AlignRight }
                    RowLayout {
                        Layout.fillWidth: true
                        TextField {
                            Layout.fillWidth: true
                            readOnly: true
                            text: page.cfg.output.directory
                        }
                        Button {
                            text: qsTr("Browse…")
                            icon.name: "folder-open"
                            onClicked: folderDialog.open()
                        }
                    }

                    Item { implicitWidth: 1 }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.7
                        text: qsTr("Changing capture settings restarts the replay buffer, which empties it.")
                    }
                }
            }

            // -- Shortcuts ----------------------------------------------
            ScrollView {
                id: keysScroll
                contentWidth: availableWidth

                ColumnLayout {
                    width: Math.min(keysScroll.availableWidth - 48, 680)
                    x: 24
                    y: 24
                    spacing: 14

                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: qsTr("Rearview registers its shortcuts with your desktop through the "
                                   + "Global Shortcuts portal, so they work while a game has focus. "
                                   + "Your desktop asks once to approve them. On KDE Plasma you change "
                                   + "them in System Settings → Keyboard → Shortcuts.")
                    }

                    GridLayout {
                        columns: 2
                        columnSpacing: 16
                        rowSpacing: 8
                        Label { text: qsTr("Save last 30 s:"); Layout.alignment: Qt.AlignRight }
                        Label { text: page.cfg.hotkeys.save_30; font.family: "monospace" }
                        Label { text: qsTr("Save last 1 min:"); Layout.alignment: Qt.AlignRight }
                        Label { text: page.cfg.hotkeys.save_60; font.family: "monospace" }
                        Label { text: qsTr("Save whole buffer:"); Layout.alignment: Qt.AlignRight }
                        Label { text: page.cfg.hotkeys.save_full; font.family: "monospace" }
                        Label { text: qsTr("Pause or resume:"); Layout.alignment: Qt.AlignRight }
                        Label { text: page.cfg.hotkeys.toggle_pause; font.family: "monospace" }
                    }

                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: qsTr("These are suggestions; your desktop decides the final keys. "
                                   + "On desktops without the portal, bind these commands yourself:")
                    }

                    TextArea {
                        Layout.fillWidth: true
                        readOnly: true
                        selectByMouse: true
                        font.family: "monospace"
                        text: "rearview save 30\nrearview save 60\nrearview save full\nrearview toggle-pause"
                    }
                }
            }

            // -- Discord ------------------------------------------------
            ScrollView {
                id: discordScroll
                contentWidth: availableWidth

                ColumnLayout {
                    width: Math.min(discordScroll.availableWidth - 48, 680)
                    x: 24
                    y: 24
                    spacing: 12

                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: qsTr("Rearview copies the clip and can open a Discord channel for you. "
                                   + "You paste and send it yourself, so no Discord login is needed.")
                    }

                    Label { text: qsTr("Channels to open"); font.weight: Font.DemiBold }

                    Repeater {
                        model: backend.channels
                        delegate: RowLayout {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            Label { text: modelData.name; font.weight: Font.Medium }
                            Label {
                                Layout.fillWidth: true
                                text: modelData.link
                                elide: Text.ElideMiddle
                                opacity: 0.7
                            }
                            ToolButton {
                                icon.name: "list-remove"
                                text: qsTr("Remove")
                                display: AbstractButton.IconOnly
                                onClicked: backend.removeChannel(index)
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        TextField {
                            id: channelName
                            Layout.preferredWidth: 160
                            placeholderText: qsTr("Name, e.g. #clips")
                        }
                        TextField {
                            id: channelLink
                            Layout.fillWidth: true
                            placeholderText: qsTr("Paste a channel link")
                        }
                        Button {
                            text: qsTr("Add")
                            icon.name: "list-add"
                            enabled: channelLink.text.length > 0
                            onClicked: {
                                backend.addChannel(channelName.text, channelLink.text)
                                channelName.clear()
                                channelLink.clear()
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.7
                        text: qsTr("In Discord, right-click a channel and choose Copy Link.")
                    }

                    RowLayout {
                        Label { text: qsTr("Default size:") }
                        ComboBox {
                            textRole: "text"
                            valueRole: "value"
                            model: [
                                { value: 20, text: qsTr("20 MB (free accounts)") },
                                { value: 50, text: qsTr("50 MB (Nitro Basic)") },
                                { value: 0, text: qsTr("Original file") }
                            ]
                            Component.onCompleted: currentIndex = Math.max(0, indexOfValue(page.cfg.share.default_target_mb))
                            onActivated: backend.setSetting("share", "default_target_mb", currentValue)
                        }
                    }
                }
            }
        }
    }

    FolderDialog {
        id: folderDialog
        onAccepted: backend.setOutputDir(selectedFolder)
    }
}
