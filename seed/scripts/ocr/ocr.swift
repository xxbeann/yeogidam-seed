// Apple Vision 으로 이미지 안 글자를 읽는다(한국어+영어). 사용: ocr <이미지 경로>... → 각 이미지마다 JSON 한 줄 {file, lines:[{text, conf}]}
import Foundation
import Vision
import AppKit

func ocr(_ path: String) -> [[String: Any]] {
    guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { return [] }
    var out: [[String: Any]] = []
    let req = VNRecognizeTextRequest { r, _ in
        guard let obs = r.results as? [VNRecognizedTextObservation] else { return }
        for o in obs {
            if let c = o.topCandidates(1).first {
                out.append(["text": c.string, "conf": Double(c.confidence), "y": Double(1.0 - o.boundingBox.midY), "x": Double(o.boundingBox.minX)])
            }
        }
    }
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["ko-KR", "en-US"]
    req.usesLanguageCorrection = true
    let h = VNImageRequestHandler(cgImage: cg, options: [:])
    try? h.perform([req])
    out.sort { ($0["y"] as! Double, $0["x"] as! Double) < ($1["y"] as! Double, $1["x"] as! Double) }
    return out
}
for p in CommandLine.arguments.dropFirst() {
    let lines = ocr(p)
    let obj: [String: Any] = ["file": p, "lines": lines]
    if let d = try? JSONSerialization.data(withJSONObject: obj), let s = String(data: d, encoding: .utf8) { print(s) }
}
