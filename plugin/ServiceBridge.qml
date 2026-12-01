import QtQml
import "ipc" 1.0 as Ipc

QtObject {
    readonly property var service: Ipc.Client
}
