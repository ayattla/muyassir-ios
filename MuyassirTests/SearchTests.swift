import XCTest
@testable import Muyassir

final class SearchTests: XCTestCase {
    func testOneTypoStillFinds() {
        XCTAssertTrue(Tools.near("ضغت", "ضغط"))
        XCTAssertTrue(Tools.near("فاتوره", "فاتور"))
        XCTAssertFalse(Tools.near("دمج", "قص"))
        let r = Tools.search("فاتوره", usage: [:]).map(\.id)
        XCTAssertTrue(r.contains("invoice"))
        let typo = Tools.search("فاتورت", usage: [:]).map(\.id)
        XCTAssertTrue(typo.contains("invoice"), "one typo should still find the invoice tool")
    }
}
