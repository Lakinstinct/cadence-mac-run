// winlist <OwnerName>   prints one line per on-screen window of that app: id layer x y w h title
// Reading window ids and bounds of another app needs Screen Recording permission on macOS 15+; the runner has it.
import CoreGraphics
import Foundation
let owner = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : ""
let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
for w in list {
  guard let o = w[kCGWindowOwnerName as String] as? String, owner.isEmpty || o == owner else { continue }
  let b = w[kCGWindowBounds as String] as? [String: Double] ?? [:]
  let t = (w[kCGWindowName as String] as? String) ?? ""
  print("\(w[kCGWindowNumber as String] ?? 0) \(w[kCGWindowLayer as String] ?? 0) \(Int(b["X"] ?? 0)) \(Int(b["Y"] ?? 0)) \(Int(b["Width"] ?? 0)) \(Int(b["Height"] ?? 0)) \(t)")
}
