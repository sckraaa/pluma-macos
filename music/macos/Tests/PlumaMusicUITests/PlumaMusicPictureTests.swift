import CoreGraphics
import ImageIO
@testable import PlumaMusicUI
import XCTest

final class PlumaMusicPictureTests: XCTestCase {
    private func picture(width: Int, height: Int) throws -> String {
        let context = try XCTUnwrap(CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue))
        context.setFillColor(CGColor(red: 1, green: 0, blue: 0, alpha: 1))
        context.fill(CGRect(x: 0, y: 0, width: width, height: height))
        let path = NSTemporaryDirectory() + UUID().uuidString + ".png"
        let destination = try XCTUnwrap(CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL, "public.png" as CFString, 1, nil))
        CGImageDestinationAddImage(destination, try XCTUnwrap(context.makeImage()), nil)
        XCTAssertTrue(CGImageDestinationFinalize(destination))
        addTeardownBlock { try? FileManager.default.removeItem(atPath: path) }
        return path
    }

    private func size(_ data: Data?) throws -> [Int] {
        let source = try XCTUnwrap(CGImageSourceCreateWithData(try XCTUnwrap(data) as CFData, nil))
        XCTAssertEqual(CGImageSourceGetType(source) as String?, "public.jpeg")
        let image = try XCTUnwrap(CGImageSourceCreateImageAtIndex(source, 0, nil))
        return [image.width, image.height]
    }

    func testACoverIsASquareNoLargerThanTheServerKeeps() throws {
        XCTAssertEqual(try size(PlumaMusicPicture.cover(path: picture(width: 3000, height: 2000))), [1000, 1000])
        XCTAssertEqual(try size(PlumaMusicPicture.cover(path: picture(width: 1200, height: 4000))), [1000, 1000])
    }

    func testASmallPictureIsNotBlownUp() throws {
        XCTAssertEqual(try size(PlumaMusicPicture.cover(path: picture(width: 300, height: 200))), [200, 200])
    }

    func testWhatIsNoPictureGivesNothing() {
        XCTAssertNil(PlumaMusicPicture.cover(path: "/dev/null"))
    }
}
