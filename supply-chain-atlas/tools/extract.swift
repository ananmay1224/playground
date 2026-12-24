// Read text out of PDFs and images on the Mac, without sending them to a model.
//
//   swiftc -O -o tools/.bin/extract tools/extract.swift   (tools/_extract.py does this for you)
//   tools/.bin/extract pdf  file.pdf      -> text, one "\f" between pages
//   tools/.bin/extract ocr  image.jpg [2] -> one line per text box: "x0 y0 x1 y1 confidence<TAB>text"
//                                            (optional scale: OCR an upscaled copy, boxes stay in original pixels)
//
// OCR boxes are in image pixels with the origin top-left, so rows sort by y and
// columns by x. tools/_extract.py groups them into table rows.
import Foundation
import PDFKit
import Vision
import AppKit

func fail(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

let args = CommandLine.arguments
if args.count < 3 { fail("usage: extract pdf <file> | extract ocr <image> [scale]") }
let url = URL(fileURLWithPath: args[2])

switch args[1] {
case "pdf":
    guard let doc = PDFDocument(url: url) else { fail("can't open PDF: \(args[2])") }
    var pages: [String] = []
    for i in 0..<doc.pageCount { pages.append(doc.page(at: i)?.string ?? "") }
    print(pages.joined(separator: "\u{0C}"))

case "ocr":
    guard let img = NSImage(contentsOf: url),
          let src = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { fail("can't open image: \(args[2])") }
    // Optional upscale: Vision misreads small digits (7 as 1) that it reads fine at 2x.
    // Boxes are still reported in the original image's pixels.
    let scale = args.count > 3 ? Double(args[3]) ?? 1 : 1
    var cg = src
    if scale != 1 {
        let sw = Int(Double(src.width) * scale), sh = Int(Double(src.height) * scale)
        guard let ctx = CGContext(data: nil, width: sw, height: sh, bitsPerComponent: 8, bytesPerRow: 0,
                                  space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { fail("can't scale") }
        ctx.interpolationQuality = .high
        ctx.draw(src, in: CGRect(x: 0, y: 0, width: sw, height: sh))
        cg = ctx.makeImage()!
    }
    let w = Double(src.width), h = Double(src.height)
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false      // it "corrects" numbers and vendor names
    req.recognitionLanguages = ["en-US"]
    do { try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req]) } catch { fail("OCR failed: \(error)") }
    for obs in req.results ?? [] {
        guard let top = obs.topCandidates(1).first else { continue }
        let b = obs.boundingBox            // normalised, origin bottom-left
        let x0 = b.minX * w, x1 = b.maxX * w
        let y0 = (1 - b.maxY) * h, y1 = (1 - b.minY) * h
        print(String(format: "%.0f %.0f %.0f %.0f %.2f\t", x0, y0, x1, y1, top.confidence) + top.string)
    }

default:
    fail("unknown mode \(args[1]); use pdf or ocr")
}
