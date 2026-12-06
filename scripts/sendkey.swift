// sendkey: real keyboard and mouse events for a macOS runner (needs Accessibility; granted via scripts/grant-tcc.sh).
//   sendkey key <k> [mods]      mods joined with +, from: ctrl opt cmd shift   e.g. sendkey key l ctrl+opt
//   sendkey type "some text"    types unicode text, no hotkeys
//   sendkey click <x> <y>       left click at screen point (menu bar item centers etc.)
// k is a letter, digit, return, esc, tab, space, comma, period, delete.
import CoreGraphics
import Foundation

let codes: [String: CGKeyCode] = [
  "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13,
  "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25, "7": 26,
  "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, "n": 45, "m": 46,
  "return": 36, "tab": 48, "space": 49, "delete": 51, "esc": 53, "comma": 43, "period": 47, "left": 123, "right": 124, "down": 125, "up": 126,
]
let modCodes: [(String, CGKeyCode, CGEventFlags)] = [
  ("ctrl", 59, .maskControl), ("opt", 58, .maskAlternate), ("cmd", 55, .maskCommand), ("shift", 56, .maskShift),
]
let src = CGEventSource(stateID: .hidSystemState)

func post(_ e: CGEvent?) { e?.post(tap: .cghidEventTap); usleep(25_000) }

func key(_ code: CGKeyCode, mods: [String]) {
  var flags = CGEventFlags()
  let active = modCodes.filter { mods.contains($0.0) }
  for m in active { flags.insert(m.2); let e = CGEvent(keyboardEventSource: src, virtualKey: m.1, keyDown: true); e?.flags = flags; post(e) }
  let d = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: true); d?.flags = flags; post(d)
  usleep(80_000)
  let u = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: false); u?.flags = flags; post(u)
  for m in active.reversed() { flags.remove(m.2); let e = CGEvent(keyboardEventSource: src, virtualKey: m.1, keyDown: false); e?.flags = flags; post(e) }
}

func typeText(_ s: String) {
  for ch in s.utf16 {
    var c = ch
    let d = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: true); d?.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c); post(d)
    let u = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: false); u?.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c); post(u)
    usleep(15_000)
  }
}

func click(_ x: Double, _ y: Double) {
  let p = CGPoint(x: x, y: y)
  post(CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: p, mouseButton: .left))
  usleep(150_000)
  post(CGEvent(mouseEventSource: src, mouseType: .leftMouseDown, mouseCursorPosition: p, mouseButton: .left))
  usleep(80_000)
  post(CGEvent(mouseEventSource: src, mouseType: .leftMouseUp, mouseCursorPosition: p, mouseButton: .left))
}

func rclick(_ x: Double, _ y: Double) {
  let p = CGPoint(x: x, y: y)
  post(CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: p, mouseButton: .right))
  usleep(150_000)
  post(CGEvent(mouseEventSource: src, mouseType: .rightMouseDown, mouseCursorPosition: p, mouseButton: .right))
  usleep(80_000)
  post(CGEvent(mouseEventSource: src, mouseType: .rightMouseUp, mouseCursorPosition: p, mouseButton: .right))
}

let a = CommandLine.arguments
guard a.count >= 3 else { print("usage: sendkey key <k> [mods] | type <text> | click <x> <y>"); exit(2) }
switch a[1] {
case "key":
  guard let c = codes[a[2].lowercased()] else { print("unknown key \(a[2])"); exit(2) }
  key(c, mods: a.count > 3 ? a[3].split(separator: "+").map(String.init) : [])
case "type": typeText(a[2])
case "click": guard a.count >= 4, let x = Double(a[2]), let y = Double(a[3]) else { exit(2) }; click(x, y)
case "rclick": guard a.count >= 4, let x = Double(a[2]), let y = Double(a[3]) else { exit(2) }; rclick(x, y)
default: print("unknown command"); exit(2)
}
print("sent \(a[1]) \(a[2...].joined(separator: " "))")
