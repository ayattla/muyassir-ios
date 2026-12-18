import XCTest
import UIKit
@testable import Muyassir

final class NewToolsTests: XCTestCase {
    func testApaBookArabic() { XCTAssertEqual(Cite.make(style: 0, kind: 0, author: "العتيبي، محمد", year: "2020", title: "مهارات البحث", where: "دار المعرفة", url: ""), "العتيبي، محمد. (2020). مهارات البحث. دار المعرفة.") }
    func testApaWebsite() { XCTAssertEqual(Cite.make(style: 0, kind: 1, author: "Smith, J.", year: "2024", title: "Study tips", where: "Edu Site", url: "https://a.b"), "Smith, J. (2024). Study tips. Edu Site. https://a.b") }
    func testMlaBook() { XCTAssertEqual(Cite.make(style: 1, kind: 0, author: "Doe, Jane", year: "2019", title: "Writing", where: "Penguin", url: ""), "Doe, Jane. Writing. Penguin, 2019.") }
    func testMlaArticleArabic() { XCTAssertEqual(Cite.make(style: 1, kind: 2, author: "أحمد، فواز", year: "2023", title: "التعلم الذاتي", where: "مجلة التعليم", url: ""), "أحمد، فواز. \"التعلم الذاتي.\" مجلة التعليم، 2023.") }
    func testMissingYear() { XCTAssertEqual(Cite.make(style: 0, kind: 0, author: "", year: "", title: "عنوان", where: "", url: ""), "مؤلف غير معروف. (د.ت). عنوان.") }
    func testMergeSizes() {
        func img(_ w: CGFloat, _ h: CGFloat) -> UIImage { let f = UIGraphicsImageRendererFormat(); f.scale = 1; return UIGraphicsImageRenderer(size: CGSize(width: w, height: h), format: f).image { _ in } }
        let v = ImageEngine.merge([img(800, 600), img(400, 600)], vertical: true, gap: 24)
        XCTAssertEqual(v.size.width * v.scale, 448); XCTAssertEqual(v.size.height * v.scale, 972)
        let h = ImageEngine.merge([img(800, 600), img(400, 600)], vertical: false, gap: 0)
        XCTAssertEqual(h.size.width * h.scale, 1200); XCTAssertEqual(h.size.height * h.scale, 600)
    }
    func testGroups() {
        let n = TextTools.names("أحمد\n سارة \n\nأحمد\nخالد\nمنى\nفهد\nريم\nعلي")
        XCTAssertEqual(n.count, 7)
        let g = TextTools.groups(n, 3); XCTAssertEqual(g.map(\.count), [3, 2, 2]); XCTAssertEqual(Set(g.flatMap { $0 }), Set(n))
        XCTAssertEqual(TextTools.groups(n, 20).count, 7)
    }
}
