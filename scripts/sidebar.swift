// Optional read-only verification. Only report the requested link and its project.
import Cocoa
import ApplicationServices

let app = AXUIElementCreateApplication(pid_t(CommandLine.arguments[1])!)
let target = CommandLine.arguments[2]
let project = CommandLine.arguments[3]
func attribute(_ node: AXUIElement, _ key: String) -> CFTypeRef? {
    var value: CFTypeRef?
    AXUIElementCopyAttributeValue(node, key as CFString, &value)
    return value
}

// In the native sidebar the project heading and each conversation occupy sibling rows.
func search(_ node: AXUIElement, _ path: [Int], _ headings: inout [[Int]: Bool]) -> Bool {
    let role = attribute(node,"AXRole") as? String
    if role == "AXHeading", path.count >= 4 {
        headings[Array(path.dropLast(4))] = ["AXTitle","AXDescription","AXValue"].contains {
            (attribute(node, $0) as? String) == project
        }
    }
    if role == "AXLink", path.count >= 4, headings[Array(path.dropLast(4))] == true,
       let link = attribute(node,"AXURL") as? URL,
       link.absoluteString.components(separatedBy: CharacterSet(charactersIn:"/?#&=")).contains(target) {
        return true
    }
    for (i, child) in (attribute(node,"AXChildren") as? [AXUIElement] ?? []).enumerated() {
        if search(child, path + [i], &headings) { return true }
    }
    return false
}
let start = Date()
let trusted = AXIsProcessTrusted()
var matched = false
if trusted {
    repeat {
        for window in attribute(app,"AXWindows") as? [AXUIElement] ?? [] {
            var headings = [[Int]: Bool]()
            if search(window, [], &headings) { matched = true; break }
        }
        if !matched { Thread.sleep(forTimeInterval: 0.6) }
    } while !matched && Date().timeIntervalSince(start) < 12
}
let result: [String: Any] = ["matched":matched, "trusted":trusted,
    "front": (attribute(app,"AXFrontmost") as? Bool ?? false), "elapsed":Date().timeIntervalSince(start)]
print(String(data: try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]),encoding:.utf8)!)
