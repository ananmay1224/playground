// Headless check of index.html with WebKit (no Node or Chrome needed on macOS).
// Build: swiftc -O -o /tmp/shot tools/screenshot.swift
// Run:   /tmp/shot "$PWD/index.html" /tmp/shots "js step 1" "js step 2" ...
// Each step runs, waits 1.2 s, then saves step-N.png. Prints JS errors at the end.
import Cocoa
import WebKit
// usage: shot <html> <outdir> <js-step>...   Each step runs, waits, then saves step-N.png.
let args = CommandLine.arguments
let page = URL(fileURLWithPath: args[1]), out = args[2]
let steps = Array(args.dropFirst(3))
let app = NSApplication.shared
let cfg = WKWebViewConfiguration()
let errJS = "window.__errs=[];window.addEventListener('error',e=>window.__errs.push(e.message+' @'+e.lineno));"
cfg.userContentController.addUserScript(WKUserScript(source: errJS, injectionTime: .atDocumentStart, forMainFrameOnly: true))
let web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1320, height: 1500), configuration: cfg)
let win = NSWindow(contentRect: web.frame, styleMask: [.borderless], backing: .buffered, defer: false)
win.contentView = web
web.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
func snap(_ i: Int, done: @escaping () -> Void) {
    web.takeSnapshot(with: nil) { img, _ in
        if let img = img, let t = img.tiffRepresentation, let b = NSBitmapImageRep(data: t),
           let png = b.representation(using: .png, properties: [:]) {
            try? png.write(to: URL(fileURLWithPath: "\(out)/step-\(i).png"))
        }
        done()
    }
}
func run(_ i: Int) {
    if i >= steps.count {
        web.evaluateJavaScript("JSON.stringify(window.__errs)") { r, _ in print("errors:", r ?? "nil"); exit(0) }
        return
    }
    web.evaluateJavaScript(steps[i]) { r, e in
        print("step \(i):", r ?? "", e.map { "\($0)" } ?? "")
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { snap(i) { run(i + 1) } }
    }
}
DispatchQueue.main.asyncAfter(deadline: .now() + 4) { run(0) }
app.run()
